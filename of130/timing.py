"""Static timing of a placed and routed OF130 design, from the delay classes measured on the routed tile.

The tile's pin-to-pin delays come from OpenSTA on the signed-off tile netlist with its parasitics
(flow/tile/arcs.tcl, written by flow/tile/gen_arcs.py, run by tools/tile_arcs.sh):
  pass_<d>            a segment passing through a tile            (segment in -> segment out, one hop)
  end<e>_drv<d>       a segment end driving a new segment          (routing mux only, cell held constant)
  <src>_f             a cell input to the cell output              (src = nb, g, end<e>)
  <src>_cdrv<d>       a cell input through the cell to a segment it starts
  clk_f, clk_drv<d>   user flip-flop: global clock pin to the output / to a segment it starts (propagated clock)
  <src>_setup         a cell input to the flip-flop D pin, plus setup, minus capture clock insertion
Each class is the worst over its bits and over every configuration of the muxes. Outputs see 12 fF
(a tile input plus about 60 um of channel wire); the wire between two neighbouring tiles adds no delay of its own.

    python3 -m of130.timing --show results/tile/arcs_ss_100C_1v60.txt
"""
import re
import sys

from . import arch as A


def parse(path):
    arcs, name, block = {}, None, []

    def close():
        if name is None:
            return
        txt = "\n".join(block)
        if "No paths found" in txt:
            return
        arr = re.search(r"^\s*(-?[\d.]+)\s+data arrival time", txt, re.M)
        if not arr:
            return
        v = float(arr.group(1))
        if name.endswith("_setup"):
            setup = re.search(r"(-?[\d.]+)\s+(-?[\d.]+)\s+library setup time", txt)
            lat = re.findall(r"(-?[\d.]+)\s+(-?[\d.]+)\s+clock network delay", txt)
            cap = float(lat[-1][0]) if len(lat) >= 2 else 0.0
            v = v + (-float(setup.group(1)) if setup else 0.0) - cap
        arcs[name] = v

    for line in open(path):
        if line.startswith("ARC "):
            close()
            name, block = line.split()[1], []
        else:
            block.append(line.rstrip("\n"))
    close()
    return arcs


def analyse(F, cells, sel, arcs, io_in=0.0):
    """Arrival times over the routed design. Returns a report dict: critical path to a flip-flop (period),
    worst pad-to-pad combinational delay, and the arrival at every cell."""
    at = {tuple(c["at"]): c for c in cells}
    get = lambda k: arcs.get(k, 0.0)
    imux = A.imux_sources()
    memo_f, memo_s = {}, {}

    def pin_sources(x, y):
        """[(cls, arrival)] for the used inputs of the cell at (x, y)."""
        out = []
        for k in range(3):
            node = ("I", x, y, k)
            if node not in sel:
                continue
            src = imux[sel[node]]
            if src[0] == "nb":
                _, dx, dy = A.NB[[n[0] for n in A.NB].index(src[1])]
                if F.inside(x + dx, y + dy):
                    out.append(("nb", arr_f(x + dx, y + dy), k))
                else:
                    out.append(("nb", io_in, k))
            elif src[0] == "end":
                _, e, s = src
                dx, dy = A.STEP[e]
                out.append((f"end{e}", arr_end(x - s * dx, y - s * dy, e, s), k))
            elif src[0] == "g":
                out.append(("g", 0.0, k))
            elif src[0] == "self":
                out.append(("nb", arr_f(x, y) if at[(x, y)].get("mode", "comb") != "comb" else 0.0, k))
        return out

    def arr_f(x, y):
        if (x, y) in memo_f:
            return memo_f[(x, y)]
        c = at[(x, y)]
        memo_f[(x, y)] = 0.0        # loop guard (sequential feedback)
        if c.get("mode", "comb") in ("dff", "edff"):
            v = get("clk_f")
        else:
            v = max([a + get(f"{cls}_f") for cls, a, _ in pin_sources(x, y)] or [0.0])
        memo_f[(x, y)] = v
        return v

    def arr_seg(x, y, d, s):
        key = (x, y, d, s)
        if key in memo_s:
            return memo_s[key]
        memo_s[key] = 0.0
        src = A.dmux_sources(d)[sel[("S", x, y, d, s)]]
        if src[0] == "f":
            c = at[(x, y)]
            if c.get("mode", "comb") in ("dff", "edff"):
                v = get(f"clk_drv{d}")
            else:
                v = max([a + get(f"{cls}_cdrv{d}") for cls, a, _ in pin_sources(x, y)] or [0.0])
        else:
            _, e, s2 = src
            dx, dy = A.STEP[e]
            v = arr_end(x - s2 * dx, y - s2 * dy, e, s2) + get(f"end{e}_drv{d}")
        memo_s[key] = v
        return v

    def arr_end(x, y, d, s):
        return arr_seg(x, y, d, s) + (s - 1) * get(f"pass_{d}")

    period, worst_ff, comb = 0.0, None, 0.0
    for c in cells:
        x, y = c["at"]
        m = c.get("mode", "comb")
        if m in ("dff", "edff"):
            for cls, a, k in pin_sources(x, y):
                if cls == "g":
                    continue
                t = a + get(f"{cls}_setup")
                if t > period:
                    period, worst_ff = t, c["name"]
        else:
            comb = max(comb, arr_f(x, y))
    for (x, y) in at:
        arr_f(x, y)
    return {"period_ns": round(period, 3) if period else None, "fmax_mhz": round(1000.0 / period, 1) if period else None,
            "worst_endpoint": worst_ff, "worst_comb_ns": round(comb, 3),
            "arrival": {at[k]["name"]: round(v, 3) for k, v in memo_f.items()}}


def main(argv):
    if argv and argv[0] == "--show":
        for k, v in sorted(parse(argv[1]).items()):
            print(f"{k:16s} {v:8.4f}")


if __name__ == "__main__":
    main(sys.argv[1:])
