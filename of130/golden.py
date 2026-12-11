"""Reference simulation of a design netlist (cells after pnr.expand), independent of the fabric RTL.

The test vectors it writes are what the configured RTL fabric must reproduce.
A step sets the global pins and the pad inputs, lets the logic settle and records the pad outputs.
Flip-flops capture on a rising edge of their global clock, from the state settled before the edge;
tests change data and clocks in separate steps.
"""
from . import arch as A


class Sim:
    def __init__(self, F, cells, design):
        self.F, self.cells = F, cells
        self.inputs = design.get("inputs", {})
        self.globals = design.get("globals", {})
        self.val = {}
        self.q = {c["name"]: 0 for c in cells}
        self.gin = 0
        self.pads = 0

    def _net(self, n):
        if n is None:
            return 0
        if n.startswith("__pad"):
            return (self.pads >> int(n[5:])) & 1
        if n in self.globals:
            return (self.gin >> self.globals[n]) & 1
        return self.val.get(n, 0)

    def _fn(self, c):
        x = [self._net(n) for n in c["in"]]
        return (c["tt"] >> (x[0] * 4 + x[1] * 2 + x[2])) & 1

    def _clr(self, c):
        if not c.get("clr"):
            return None
        g, inv, st = c["clr"]
        return st if ((self.gin >> g) & 1) ^ inv else None

    def settle(self):
        for _ in range(4 * len(self.cells) + 4):
            changed = False
            for c in self.cells:
                m = c.get("mode", "comb")
                if m == "comb":
                    v = self._fn(c)
                elif m == "latch":
                    cl = self._clr(c)
                    if cl is not None:
                        self.q[c["name"]] = cl
                    elif (self.gin >> c["clk"]) & 1:
                        self.q[c["name"]] = self._fn(c)
                    v = self.q[c["name"]]
                else:
                    cl = self._clr(c)
                    if cl is not None:
                        self.q[c["name"]] = cl
                    v = self.q[c["name"]]
                if self.val.get(c["out"]) != v:
                    self.val[c["out"]] = v
                    changed = True
            if not changed:
                return
        raise RuntimeError("combinational loop in the design")

    def step(self, gin, pads):
        old = self.gin
        rise = gin & ~old
        if rise:
            d = {}
            for c in self.cells:
                m = c.get("mode", "comb")
                if m in ("dff", "edff") and (rise >> c["clk"]) & 1 and self._clr(c) is None:
                    if m == "dff" or self._net(c["in"][0]):
                        d[c["name"]] = self._fn(c)
            self.q.update(d)
        self.gin, self.pads = gin, pads
        self.settle()

    def pad_out(self, outputs):
        v = 0
        for net, p in outputs.items():
            v |= self._net(net) << p
        return v


def vectors(F, cells, design, steps):
    """steps: list of (gin, {input net: value}). Returns lines '<gin> <pad_in> <expected> <mask>' (binary, MSB first)."""
    sim = Sim(F, cells, design)
    mask = 0
    for p in design.get("outputs", {}).values():
        mask |= 1 << p
    lines = []
    for gin, ins in steps:
        pads = 0
        for net, v in ins.items():
            pads |= (v & 1) << design["inputs"][net]
        sim.step(gin, pads)
        exp = sim.pad_out(design.get("outputs", {}))
        b = lambda v, n: format(v, f"0{n}b")
        lines.append(f"{b(gin, A.NG)} {b(pads, F.npads)} {b(exp, F.npads)} {b(mask, F.npads)}")
    return lines
