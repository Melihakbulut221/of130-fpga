"""Verilog to OF130 bitstream: yosys synthesis and mapping, packing, simulated-annealing placement, PathFinder
routing (pnr.py), bitstream, timing (timing.py), and test vectors checked against the source RTL.

    python3 -m of130.frontend <design.v> <top> [--size 64x12] [--out build/fe] [--steps 200] [--seed 1]

Needs yosys (synthesis) and iverilog (simulation of the source RTL for the expected outputs) on PATH.
Writes <out>/<top>.bits/.vec/.ioc (for tb/tb_core.v), <top>.json (netlist after packing and placement),
<top>_report.json (sizes, routing, timing, and the agreement of three models: source RTL, packed netlist, device).

Mapping rules (what the tile can do):
  * any function of up to 3 inputs -> one logic cell ($lut from `abc -lut 3`)
  * D flip-flop, posedge clock from a global; asynchronous clear or set (either polarity) from a global;
    an active-high enable takes input x1 (edff). A LUT that only feeds the D input is packed into the same tile
    (up to 3 inputs, 2 with an enable). Latches: gate high from a global.
  * clocks and asynchronous set/clear nets become global networks: from their global pin when they are top-level
    inputs, else through the CCC-GL from the fixed tile (their driver is placed there); at most 6.
"""
import argparse
import json
import math
import os
import random
import subprocess
import sys

from . import arch as A
from . import golden, pnr, timing

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

YOSYS = """read_verilog -sv {src}
synth -top {top} -flatten
dfflegalize -cell $_DFF_P_ 0 -cell $_DFF_P??_ 0 -cell $_DFFE_PP_ 0 -cell $_DFFE_P??P_ 0 -cell $_DLATCH_P_ 0
abc -lut 3
opt_clean -purge
stat
write_json {out}
"""


class FeError(Exception):
    pass


def synth(src, top, workdir):
    out = os.path.join(workdir, top + "_yosys.json")
    script = os.path.join(workdir, top + ".ys")
    open(script, "w").write(YOSYS.format(src=os.path.abspath(src), top=top, out=out))
    r = subprocess.run(["yosys", "-q", "-l", os.path.join(workdir, top + "_yosys.log"), "-s", script], capture_output=True, text=True)
    if r.returncode:
        raise FeError("yosys failed:\n" + r.stdout[-2000:] + r.stderr[-2000:])
    return json.load(open(out))["modules"][top]


def tt_of(fn):
    return sum(fn((i >> 2) & 1, (i >> 1) & 1, i & 1) << i for i in range(8))


def netlist(mod):
    """yosys module -> (cells, ports, globals, stats). Nets are named n<bit>; constants '0'/'1'."""
    net = lambda b: b if b in ("0", "1") else f"n{b}"
    ports = {}
    for pname, p in mod["ports"].items():
        for i, b in enumerate(p["bits"]):
            ports[f"{pname}[{i}]" if len(p["bits"]) > 1 else pname] = (p["direction"], net(b))
    luts, ffs = {}, []
    other = {}
    for cname, c in mod["cells"].items():
        t, con = c["type"], c["connections"]
        if t == "$lut":
            w = int(c["parameters"]["WIDTH"], 2) if set(str(c["parameters"]["WIDTH"])) <= {"0", "1"} else int(c["parameters"]["WIDTH"])
            lut = c["parameters"]["LUT"]
            bits = [int(ch) for ch in reversed(lut)] if isinstance(lut, str) else [(lut >> i) & 1 for i in range(1 << w)]
            luts[net(con["Y"][0])] = {"name": cname, "A": [net(b) for b in con["A"]], "bits": bits}
        elif t.startswith("$_DFF") or t.startswith("$_DLATCH"):
            ffs.append({"name": cname, "type": t, **{k: net(v[0]) for k, v in con.items()}})
        else:
            other[t] = other.get(t, 0) + 1
    if other:
        raise FeError(f"cells the device cannot map: {other}")
    # fanout of every net (cell inputs and output ports)
    fo = {}
    for l in luts.values():
        for a in l["A"]:
            fo[a] = fo.get(a, 0) + 1
    for f in ffs:
        for k in ("D", "E", "R", "C"):
            if k in f:
                fo[f[k]] = fo.get(f[k], 0) + 1
    for d, n in ports.values():
        if d == "output":
            fo[n] = fo.get(n, 0) + 1

    def lut_cell(l, prefix_inputs=None):
        """3-input cell from a yosys LUT: A[0] -> x3, A[1] -> x2, A[2] -> x1; constants folded."""
        A_ = list(l["A"]) + [None] * (3 - len(l["A"]))
        pins = [A_[2], A_[1], A_[0]]           # x1, x2, x3

        def fn(x1, x2, x3):
            v = [x1, x2, x3]
            for k in range(3):
                if pins[k] in ("0", "1"):
                    v[k] = int(pins[k])
            idx = v[2] + 2 * v[1] + 4 * v[0]
            return l["bits"][idx & ((1 << len(l["A"])) - 1)] if l["A"] else l["bits"][0]
        ins = [p if p not in ("0", "1") else None for p in pins]
        return ins, tt_of(fn)

    cells, gl = [], {}
    packed = set()
    for f in ffs:
        t = f["type"]
        if t.startswith("$_DLATCH"):
            mode, clk = "latch", f["E"]
        else:
            clk = f["C"]
            mode = "edff" if t.startswith("$_DFFE") else "dff"
        gl.setdefault(clk, "clk")
        clr = None
        if "R" in f:
            # $_DFF_P<rpol><rval>_ / $_DFFE_P<rpol><rval>P_
            core = t.split("_")[2]
            rpol, rval = core[1], core[2]
            gl.setdefault(f["R"], "clr")
            clr = (f["R"], 1 if rpol == "N" else 0, int(rval))
        d = f["D"]
        lut = luts.get(d)
        if lut and fo.get(d, 0) == 1:
            ins, tt = lut_cell(lut)
            if mode != "edff":
                packed.add(d)
            elif ins[0] is None:
                # enable flip-flop: x1 is the enable, the LUT's (x2, x3) part becomes the D function
                tt = tt_of(lambda e, b, c, t0=tt: (t0 >> (b * 2 + c)) & 1)
                ins = [f["E"], ins[1], ins[2]]
                packed.add(d)
            else:
                ins, tt = [f["E"], d, None], tt_of(lambda a, b, c: b)
        elif mode == "edff":
            ins, tt = [f["E"], d if d not in ("0", "1") else None, None], tt_of(lambda a, b, c, k=d: b if k not in ("0", "1") else int(k))
        else:
            ins, tt = [d if d not in ("0", "1") else None, None, None], tt_of(lambda a, b, c, k=d: a if k not in ("0", "1") else int(k))
        cells.append({"name": f["name"], "tt": tt, "in": ins, "out": f["Q"], "mode": mode, "clk_net": clk, "clr_net": clr})
    for y, l in luts.items():
        if y in packed:
            continue
        ins, tt = lut_cell(l)
        cells.append({"name": l["name"], "tt": tt, "in": ins, "out": y, "mode": "comb"})
    # outputs tied to a constant
    for pname, (d, n) in ports.items():
        if d == "output" and n in ("0", "1"):
            cells.append({"name": f"const_{pname}", "tt": 0xFF if n == "1" else 0, "in": [None] * 3, "out": f"__const_{pname}", "mode": "comb"})
            ports[pname] = (d, f"__const_{pname}")
    return cells, ports, gl, {"luts": len(luts), "ffs": len(ffs), "packed": len(packed), "tiles": len(cells)}


def assign_globals(cells, ports, gl):
    if len(gl) > A.NG:
        raise FeError(f"{len(gl)} clock/set/clear nets, the device has {A.NG} global networks")
    inputs = {n for d, n in ports.values() if d == "input"}
    order = sorted(gl, key=lambda n: (gl[n] != "clk", n))
    gidx = {n: i for i, n in enumerate(order)}
    drivers = {c["out"]: c for c in cells}
    ccc, fixed = {}, {}
    for n, g in gidx.items():
        if n not in inputs:
            if n not in drivers:
                raise FeError(f"global net {n} has no driver")
            ccc[g] = n
    for c in cells:
        if c["mode"] != "comb":
            c["clk"] = gidx[c.pop("clk_net")]
            cn = c.pop("clr_net")
            if cn:
                c["clr"] = (gidx[cn[0]], cn[1], cn[2])
        else:
            c.pop("clk_net", None)
            c.pop("clr_net", None)
    return gidx, ccc


class Placer:
    """Simulated annealing over tile positions and pad slots, cost = sum of net bounding boxes."""

    def __init__(self, F, cells, ports, gidx, ccc, seed):
        self.F, self.cells, self.rng = F, cells, random.Random(seed)
        self.inputs = {pn: n for pn, (d, n) in ports.items() if d == "input" and n not in gidx}
        self.outputs = {pn: n for pn, (d, n) in ports.items() if d == "output"}
        corners = {(0, 0), (F.w - 1, 0), (0, F.h - 1), (F.w - 1, F.h - 1)}
        gt = {F.gint_tile(g) for g in range(A.NG)}
        self.slots = [p for p in range(F.npads) if F.pad_tile(p) not in corners and F.pad_tile(p) not in gt]
        self.io = list(self.inputs.items()) + [(pn, n) for pn, n in self.outputs.items()]
        if len(self.io) > len(self.slots):
            raise FeError(f"{len(self.io)} I/O ports, {len(self.slots)} pad positions")
        self.fixed = {}
        drivers = {c["out"]: i for i, c in enumerate(cells)}
        for g, n in ccc.items():
            self.fixed[drivers[n]] = F.gint_tile(g)
        nfree = F.ntiles - len(self.io) - len(self.fixed)
        if len(cells) - len(self.fixed) > nfree:
            raise FeError(f"{len(cells)} cells do not fit: {nfree} free tiles")
        # nets: driver + sinks as references ("c", i) or ("p", k)
        self.nets = {}
        for i, c in enumerate(cells):
            self.nets.setdefault(c["out"], set()).add(("c", i))
            for n in c["in"]:
                if n is not None and n not in gidx:
                    self.nets.setdefault(n, set()).add(("c", i))
        for k, (pn, n) in enumerate(self.io):
            if n not in gidx:
                self.nets.setdefault(n, set()).add(("p", k))
        self.nets = {n: list(v) for n, v in self.nets.items() if len(v) > 1}
        self.of = {}
        for n, refs in self.nets.items():
            for r in refs:
                self.of.setdefault(r, []).append(n)

    def pos(self, r):
        return self.cpos[r[1]] if r[0] == "c" else self.F.pad_tile(self.ppos[r[1]])

    def ncost(self, n):
        xs, ys = zip(*(self.pos(r) for r in self.nets[n]))
        return (max(xs) - min(xs)) + (max(ys) - min(ys))

    def run(self, effort=1.0):
        F, rng = self.F, self.rng
        # initial: pads spread over the slots, cells random on the free tiles
        k = len(self.io)
        step = len(self.slots) / max(k, 1)
        self.ppos = [self.slots[int(i * step)] for i in range(k)]
        used_pads = set(self.ppos)
        self.cpos = [None] * len(self.cells)
        occ = {}
        for i, t in self.fixed.items():
            self.cpos[i] = t
            occ[t] = i
        reserved = {F.pad_tile(p) for p in used_pads}
        free = [(x, y) for y in range(F.h) for x in range(F.w) if (x, y) not in occ and (x, y) not in reserved]
        rng.shuffle(free)
        for i in range(len(self.cells)):
            if self.cpos[i] is None:
                t = free.pop()
                self.cpos[i] = t
                occ[t] = i
        cost = {n: self.ncost(n) for n in self.nets}
        total = sum(cost.values())
        movable = [i for i in range(len(self.cells)) if i not in self.fixed]
        n_moves = int(effort * 400 * (len(movable) + k) + 2000)
        T = max(2.0, total / max(len(self.nets), 1))
        free_pads = [p for p in self.slots if p not in used_pads]
        tile_ok = lambda t: t not in {F.pad_tile(p) for p in self.ppos}
        reserved_tiles = {F.pad_tile(p) for p in self.ppos}
        alpha = math.exp(math.log(0.005 / T) / max(n_moves, 1)) if T > 0.005 else 1.0
        for it in range(n_moves):
            if k and (not movable or rng.random() < k / (k + len(movable))):
                a = rng.randrange(k)
                if free_pads and rng.random() < 0.5:
                    j = rng.randrange(len(free_pads))
                    newp = free_pads[j]
                    if F.pad_tile(newp) in occ:
                        T *= alpha
                        continue
                    old = self.ppos[a]
                    aff = set(self.of.get(("p", a), []))
                    before = sum(cost[n] for n in aff)
                    self.ppos[a] = newp
                    after = {n: self.ncost(n) for n in aff}
                    dc = sum(after.values()) - before
                    if dc <= 0 or rng.random() < math.exp(-dc / T):
                        cost.update(after); total += dc
                        free_pads[j] = old
                        reserved_tiles.discard(F.pad_tile(old)); reserved_tiles.add(F.pad_tile(newp))
                    else:
                        self.ppos[a] = old
                else:
                    b = rng.randrange(k)
                    if a == b:
                        continue
                    aff = set(self.of.get(("p", a), [])) | set(self.of.get(("p", b), []))
                    before = sum(cost[n] for n in aff)
                    self.ppos[a], self.ppos[b] = self.ppos[b], self.ppos[a]
                    after = {n: self.ncost(n) for n in aff}
                    dc = sum(after.values()) - before
                    if dc <= 0 or rng.random() < math.exp(-dc / T):
                        cost.update(after); total += dc
                    else:
                        self.ppos[a], self.ppos[b] = self.ppos[b], self.ppos[a]
            else:
                i = rng.choice(movable)
                x0, y0 = self.cpos[i]
                r = max(1, int(max(F.w, F.h) * T / (T + 4)))
                t = (min(F.w - 1, max(0, x0 + rng.randint(-r, r))), min(F.h - 1, max(0, y0 + rng.randint(-r, r))))
                if t == (x0, y0) or t in reserved_tiles:
                    T *= alpha
                    continue
                j = occ.get(t)
                if j is not None and j in self.fixed:
                    T *= alpha
                    continue
                aff = set(self.of.get(("c", i), [])) | (set(self.of.get(("c", j), [])) if j is not None else set())
                before = sum(cost[n] for n in aff)
                self.cpos[i] = t
                if j is not None:
                    self.cpos[j] = (x0, y0)
                after = {n: self.ncost(n) for n in aff}
                dc = sum(after.values()) - before
                if dc <= 0 or rng.random() < math.exp(-dc / T):
                    cost.update(after); total += dc
                    occ[t] = i
                    if j is not None:
                        occ[(x0, y0)] = j
                    else:
                        del occ[(x0, y0)]
                else:
                    self.cpos[i] = (x0, y0)
                    if j is not None:
                        self.cpos[j] = t
            T *= alpha
        return total


def build(src, top, W, H, out, steps_n=200, seed=1, effort=1.0):
    os.makedirs(out, exist_ok=True)
    F = A.Fabric(W, H)
    mod = synth(src, top, out)
    cells, ports, gl, nst = netlist(mod)
    gidx, ccc = assign_globals(cells, ports, gl)
    pl = Placer(F, cells, ports, gidx, ccc, seed)
    hpwl = pl.run(effort)
    for c, t in zip(cells, pl.cpos):
        c["at"] = t
    inputs = {n: pl.ppos[k] for k, (pn, n) in enumerate(pl.io) if pn in pl.inputs}
    outputs = {}
    pad_of = {}
    for k, (pn, n) in enumerate(pl.io):
        pad_of[pn] = pl.ppos[k]
        if pn in pl.outputs:
            outputs[f"{n}@{pn}"] = pl.ppos[k]
    design = {"w": W, "h": H, "inputs": inputs, "globals": gidx, "ccc": ccc, "cells": cells, "outputs": {}}
    for pn, n in pl.outputs.items():
        design["outputs"].setdefault(n, pad_of[pn])
    extra = {pn: (n, pad_of[pn]) for pn, n in pl.outputs.items() if design["outputs"][n] != pad_of[pn]}
    # second and later pads of the same net: buffer cells added by pnr through a renamed copy
    for pn, (n, p) in extra.items():
        cp = f"__dup_{pn}"
        design["cells"].append({"name": f"dup_{pn}", "tt": 0xF0, "in": [n, None, None], "out": cp, "mode": "comb", "at": F.pad_tile(p)})
        design["outputs"][cp] = p
    Fx, xcells, io, bits, stats, sel = pnr.place_route(design, seed)
    # stimulus: clocks are toggled in their own steps, set/clear nets held active for the first cycles
    rng = random.Random(seed + 7)
    data_ports = [pn for pn, (d, n) in ports.items() if d == "input" and n not in gidx]
    clk_ports = [pn for pn, (d, n) in ports.items() if d == "input" and n in gidx and gl[n] == "clk"]
    clr_ports = [pn for pn, (d, n) in ports.items() if d == "input" and n in gidx and gl[n] == "clr"]
    clr_active = {}
    for c in cells:
        if c.get("clr"):
            for pn in clr_ports:
                if ports[pn][1] == [n for n, g in gidx.items() if g == c["clr"][0]][0]:
                    clr_active[pn] = 1 - c["clr"][1]
    stim = []
    for i in range(steps_n):
        vals = {pn: rng.randint(0, 1) for pn in data_ports}
        for pn in clr_ports:
            act = clr_active.get(pn, 1)
            vals[pn] = act if (i < 3 or rng.random() < 0.02) else 1 - act
        stim.append(({**vals, **{pn: 0 for pn in clk_ports}}))
        stim.append(({**vals, **{pn: 1 for pn in clk_ports}}))
    # expected outputs: the source RTL in iverilog
    exp = rtl_sim(src, top, ports, stim, out)
    # the packed netlist in the reference model, and the vectors for the device bench
    steps = []
    for v in stim:
        g = sum(v[pn] << gidx[ports[pn][1]] for pn in ports if ports[pn][0] == "input" and ports[pn][1] in gidx)
        steps.append((g, {ports[pn][1]: v[pn] for pn in data_ports}))
    vec = golden.vectors(Fx, xcells, io, design, steps)
    mism = 0
    for i, line in enumerate(vec):
        outv = line.split()[2]
        for pn, n in pl.outputs.items():
            p = pad_of[pn]
            got = int(outv[len(outv) - 1 - p])
            if exp[i][pn] in (0, 1) and got != exp[i][pn]:
                mism += 1
    name = top
    for ext, txt in (("bits", "\n".join(map(str, bits))), ("vec", "\n".join(vec)), ("ioc", golden.static_controls(Fx, io))):
        open(os.path.join(out, f"{name}.{ext}"), "w").write(txt + "\n")
    rep = {"design": top, "device": f"{W}x{H}", "synthesis": nst, "globals": {n: g for n, g in gidx.items()}, "ccc": ccc,
           "io": len(pl.io), "hpwl": hpwl, "route": stats, "rtl_vs_netlist_mismatches": mism, "steps": len(stim),
           "pads": pad_of}
    arcdir = os.path.join(ROOT, "results", "tile")
    for corner in ("tt_025C_1v80", "ss_100C_1v60", "ff_n40C_1v95"):
        f = os.path.join(arcdir, f"arcs_{corner}.txt")
        if os.path.exists(f):
            t = timing.analyse(Fx, xcells, sel, timing.parse(f))
            rep[f"timing_{corner}"] = {k: v for k, v in t.items() if k != "arrival"}
    json.dump(rep, open(os.path.join(out, f"{name}_report.json"), "w"), indent=1)
    json.dump({"cells": xcells, "io": {str(k): v for k, v in io.items()}}, open(os.path.join(out, f"{name}.json"), "w"), indent=1, default=str)
    return rep, f"{name} {W}x{H} {Fx.npads} {Fx.chain_bits}"


def rtl_sim(src, top, ports, stim, out):
    """Simulate the source RTL in iverilog on the same steps; returns [{output port: 0/1/x}]."""
    ins = [pn for pn, (d, _) in ports.items() if d == "input"]
    outs = [pn for pn, (d, _) in ports.items() if d == "output"]
    base = lambda pn: pn.split("[")[0]
    widths = {}
    for pn in ports:
        b = base(pn)
        widths[b] = widths.get(b, 0) + 1
    L = ["`timescale 1ns/1ps", "module tb_src;"]
    for b in dict.fromkeys(base(pn) for pn in ins):
        L.append(f"    reg [{widths[b] - 1}:0] {b} = 0;")
    for b in dict.fromkeys(base(pn) for pn in outs):
        L.append(f"    wire [{widths[b] - 1}:0] {b};")
    conns = ", ".join(f".{b}({b})" for b in dict.fromkeys(base(pn) for pn in ports))
    L.append(f"    {top} dut ({conns});")
    L.append("    integer fd, r; reg [4095:0] v;")
    L.append("    initial begin")
    L.append(f"        fd = $fopen(\"{os.path.abspath(os.path.join(out, top + '_stim.txt'))}\", \"r\");")
    L.append("        while (!$feof(fd)) begin")
    L.append(f"            r = $fscanf(fd, \"%b\\n\", v);")
    for k, pn in enumerate(ins):
        b = base(pn)
        idx = pn[len(b):]
        L.append(f"            {b}{idx} = v[{k}];")
    L.append("            #10;")
    L.append("            $display(\"OUT %b\", {" + ", ".join(f"{base(pn)}{pn[len(base(pn)):]}" for pn in reversed(outs)) + "});")
    L.append("        end")
    L.append("        $finish;")
    L.append("    end")
    L.append("endmodule")
    tbf = os.path.join(out, top + "_tb_src.v")
    open(tbf, "w").write("\n".join(L) + "\n")
    with open(os.path.join(out, top + "_stim.txt"), "w") as f:
        for v in stim:
            f.write("".join(str(v.get(pn, 0)) for pn in reversed(ins)) + "\n")
    exe = os.path.join(out, top + "_src.vvp")
    r = subprocess.run(["iverilog", "-g2012", "-o", exe, tbf, os.path.abspath(src)], capture_output=True, text=True)
    if r.returncode:
        raise FeError("iverilog (source RTL) failed:\n" + r.stdout + r.stderr)
    r = subprocess.run(["vvp", "-n", exe], capture_output=True, text=True)
    res = []
    for line in r.stdout.splitlines():
        if line.startswith("OUT "):
            s = line[4:].strip()
            res.append({pn: (int(s[len(s) - 1 - k]) if s[len(s) - 1 - k] in "01" else "x") for k, pn in enumerate(outs)})
    if len(res) != len(stim):
        raise FeError(f"source simulation gave {len(res)} of {len(stim)} steps")
    return res


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("top")
    ap.add_argument("--size", default="64x12")
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "fe"))
    ap.add_argument("--steps", type=int, default=200)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--manifest")
    a = ap.parse_args(argv)
    W, H = map(int, a.size.split("x"))
    rep, man = build(a.src, a.top, W, H, a.out, a.steps, a.seed)
    print(json.dumps({k: v for k, v in rep.items() if k != "pads"}, indent=1))
    if a.manifest:
        open(a.manifest, "a").write(man + "\n")
    if rep["rtl_vs_netlist_mismatches"]:
        sys.exit(2)


if __name__ == "__main__":
    main(sys.argv[1:])
