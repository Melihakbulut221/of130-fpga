"""Reference simulation of a design netlist (cells after pnr.expand), independent of the device RTL.

The test vectors it writes are what the configured RTL device must reproduce.
A step sets the global pins and the pad inputs, lets the logic settle and records every pad's output and enable.
Flip-flops capture on a rising edge of their global network, from the state settled before the edge; a global fed
from an internal net (CCC-GL) is followed until nothing changes. Tests change data and pin clocks in separate steps.
"""
from . import arch as A


class Sim:
    def __init__(self, F, cells, io, design):
        self.F, self.cells, self.io = F, cells, io
        self.globals = design.get("globals", {})
        self.ccc = design.get("ccc", {})
        self.val = {}
        self.q = {c["name"]: 0 for c in cells}
        self.gpad = 0
        self.pads = 0
        self.geff = 0
        self.at = {tuple(c["at"]): c for c in cells}

    def _pad_in(self, p):
        v = self.io.get(p, {})
        if v.get("inp_dis"):
            return 0
        return ((self.pads >> p) & 1) ^ int(v.get("inv_in", 0))

    def _gval(self, g):
        if g in self.ccc:
            return self.tile_val(self.F.gint_tile(g))     # CCC-GL: the output of the fixed tile
        return (self.gpad >> g) & 1

    def _net(self, n):
        if n is None:
            return 0
        if n.startswith("__raw_"):
            return self.val.get(n[6:], 0)
        if n.startswith("__pad"):
            return self._pad_in(int(n[5:]))
        if n in self.globals:
            return self._gval(self.globals[n])
        return self.val.get(n, 0)

    def _fn(self, c):
        x = [self._net(n) ^ inv for n, inv in zip(c["in"], c.get("inv", [0, 0, 0]))]
        return (c["tt"] >> (x[0] * 4 + x[1] * 2 + x[2])) & 1

    def _glob(self, g):
        return (self.geff >> g) & 1

    def _clr(self, c):
        if not c.get("clr"):
            return None
        g, inv, st = c["clr"]
        return st if self._glob(g) ^ inv else None

    def settle(self):
        for _ in range(4 * len(self.cells) + 4):
            changed = False
            for c in self.cells:
                m = c.get("mode", "comb")
                if m == "comb":
                    v = self._fn(c)
                else:
                    cl = self._clr(c)
                    if cl is not None:
                        self.q[c["name"]] = cl
                    elif m == "latch" and self._glob(c["clk"]):
                        self.q[c["name"]] = self._fn(c)
                    v = self.q[c["name"]]
                if self.val.get(c["out"]) != v:
                    self.val[c["out"]] = v
                    changed = True
            if not changed:
                return
        raise RuntimeError("combinational loop in the design")

    def _geff_now(self):
        return sum(self._gval(g) << g for g in range(A.NG))

    def step(self, gpad, pads):
        self.gpad, self.pads = gpad, pads
        for _ in range(64):
            new = self._geff_now()
            rise = new & ~self.geff
            if rise:
                d = {}
                for c in self.cells:
                    m = c.get("mode", "comb")
                    if m in ("dff", "edff") and (rise >> c["clk"]) & 1 and self._clr(c) is None:
                        if m == "dff" or self._net(c["in"][0]) ^ c.get("inv", [0, 0, 0])[0]:
                            d[c["name"]] = self._fn(c)
                self.q.update(d)
            self.geff = new
            self.settle()
            if self._geff_now() == self.geff:
                return
        raise RuntimeError("internal clock does not settle")

    def tile_val(self, t):
        c = self.at.get(t)
        return self.val.get(c["out"], 0) if c else 0

    def pad_state(self):
        out = oe = 0
        for p, v in self.io.items():
            m = v.get("oe_mode", "in")
            d = self.tile_val(self.F.pad_tile(p))
            e = {"in": 0, "out": 1, "tri": self.tile_val(self.F.oe_tile(p)), "od": 1 - d}[m]
            oe |= e << p
            out |= (0 if m == "od" else d) << p
        return out, oe


def static_controls(F, io):
    """Expected pad-cell controls: pu pd slow vtrip inp_dis as NP-bit binary strings (MSB = last pad)."""
    vals = {k: 0 for k in ("pu", "pd", "slow", "vtrip", "inp_dis")}
    for p, v in io.items():
        pull = v.get("pull", "none")
        vals["pu"] |= (pull in ("up", "keeper")) << p
        vals["pd"] |= (pull in ("down", "keeper")) << p
        for k in ("slow", "vtrip", "inp_dis"):
            vals[k] |= int(v.get(k, 0)) << p
    return " ".join(format(vals[k], f"0{F.npads}b") for k in ("pu", "pd", "slow", "vtrip", "inp_dis"))


def vectors(F, cells, io, design, steps):
    """steps: list of (gpad, {input net: value}). Lines '<gpad> <pad_in> <out> <oe>' (binary, MSB first);
    the bench compares pad_oe on every pad and pad_out where oe is expected high."""
    sim = Sim(F, cells, io, design)
    lines = []
    b = lambda v, n: format(v, f"0{n}b")
    for gpad, ins in steps:
        pads = 0
        for net, v in ins.items():
            pads |= (v & 1) << design["inputs"][net]
        sim.step(gpad, pads)
        out, oe = sim.pad_state()
        lines.append(f"{b(gpad, A.NG)} {b(pads, F.npads)} {b(out, F.npads)} {b(oe, F.npads)}")
    return lines
