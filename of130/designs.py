"""Hand-placed test designs for the OF130 device: each returns (design, steps) for golden.vectors / pnr.build."""
import random

from . import arch as A


def tt(f):
    """Truth table of f(x1, x2, x3) in the index order x1*4 + x2*2 + x3."""
    return sum(f((i >> 2) & 1, (i >> 1) & 1, i & 1) << i for i in range(8))


def pads(w, h):
    F = A.Fabric(w, h)
    return lambda side, k: F.pad_index[(side, k)]


def lut_sweep(funcs):
    """Three shared inputs, one cell per function in `funcs`, every input combination."""
    w, h = 8, 6
    P = pads(w, h)
    spots = [(1, 2), (2, 2), (3, 3), (4, 3), (5, 2), (6, 3)]
    cells, outs = [], {}
    for i, f in enumerate(funcs):
        cells.append({"name": f"u{i}", "at": spots[i], "tt": f, "in": ["a", "b", "c"], "out": f"o{i}", "mode": "comb"})
        outs[f"o{i}"] = P("T", 1 + i)
    d = {"w": w, "h": h, "inputs": {"a": P("B", 2), "b": P("B", 3), "c": P("B", 4)}, "outputs": outs, "cells": cells}
    steps = [(0, {"a": (v >> 2) & 1, "b": (v >> 1) & 1, "c": v & 1}) for v in range(8)]
    return d, steps


def counter4(seed=1):
    w, h = 8, 6
    P = pads(w, h)
    clr = (1, 0, 0)          # global 1, active high, clears
    X = lambda a, b, c: a ^ b
    cells = [
        {"name": "q0", "at": (2, 2), "tt": tt(lambda a, b, c: a ^ b), "in": ["en", "q0", None], "out": "q0", "mode": "dff", "clk": 0, "clr": clr},
        {"name": "q1", "at": (3, 2), "tt": tt(lambda a, b, c: c ^ (a & b)), "in": ["en", "q0", "q1"], "out": "q1", "mode": "dff", "clk": 0, "clr": clr},
        {"name": "c1", "at": (3, 3), "tt": tt(lambda a, b, c: a & b & c), "in": ["en", "q0", "q1"], "out": "c1", "mode": "comb"},
        {"name": "q2", "at": (4, 2), "tt": tt(X), "in": ["c1", "q2", None], "out": "q2", "mode": "dff", "clk": 0, "clr": clr},
        {"name": "q3", "at": (5, 2), "tt": tt(lambda a, b, c: c ^ (a & b)), "in": ["c1", "q2", "q3"], "out": "q3", "mode": "dff", "clk": 0, "clr": clr},
    ]
    d = {"w": w, "h": h, "inputs": {"en": P("L", 2)}, "globals": {"clk": 0, "rst": 1},
         "outputs": {f"q{i}": P("T", 2 + i) for i in range(4)}, "cells": cells}
    rng = random.Random(seed)
    steps = [(0b10, {"en": 0}), (0, {"en": 0})]
    for i in range(40):
        en = 1 if i < 18 else rng.randint(0, 1)
        steps += [(0, {"en": en}), (1, {"en": en})]
    steps += [(0b10, {"en": 1}), (0, {"en": 1}), (1, {"en": 1}), (0, {"en": 1})]
    return d, steps


def adder4():
    w, h = 8, 6
    P = pads(w, h)
    ins = {f"a{i}": P("B", 1 + i) for i in range(4)}
    ins.update({f"b{i}": P("L", 1 + i) for i in range(4)})
    cells = [{"name": "s0", "at": (2, 2), "tt": tt(lambda a, b, c: a ^ b), "in": ["a0", "b0", None], "out": "s0"},
             {"name": "k1", "at": (2, 3), "tt": tt(lambda a, b, c: a & b), "in": ["a0", "b0", None], "out": "k1"}]
    for i in range(1, 4):
        cells.append({"name": f"s{i}", "at": (2 + i, 2), "tt": tt(lambda a, b, c: a ^ b ^ c), "in": [f"a{i}", f"b{i}", f"k{i}"], "out": f"s{i}"})
        cells.append({"name": f"k{i + 1}", "at": (2 + i, 3), "tt": tt(lambda a, b, c: (a & b) | (a & c) | (b & c)),
                      "in": [f"a{i}", f"b{i}", f"k{i}"], "out": f"k{i + 1}"})
    for c in cells:
        c["mode"] = "comb"
    outs = {f"s{i}": P("T", 2 + i) for i in range(4)}
    outs["k4"] = P("R", 3)
    d = {"w": w, "h": h, "inputs": ins, "outputs": outs, "cells": cells}
    steps = []
    for v in range(256):
        a, b = v & 15, v >> 4
        s = {f"a{i}": (a >> i) & 1 for i in range(4)}
        s.update({f"b{i}": (b >> i) & 1 for i in range(4)})
        steps.append((0, s))
    return d, steps


def seqmodes(seed=2):
    """Enable flip-flop, latch and a flip-flop with asynchronous set."""
    w, h = 8, 6
    P = pads(w, h)
    cells = [
        {"name": "ef", "at": (3, 2), "tt": tt(lambda a, b, c: b), "in": ["en", "d", None], "out": "ef", "mode": "edff", "clk": 0},
        {"name": "la", "at": (5, 2), "tt": tt(lambda a, b, c: a), "in": ["d", None, None], "out": "la", "mode": "latch", "clk": 2},
        {"name": "sf", "at": (4, 3), "tt": tt(lambda a, b, c: a), "in": ["d", None, None], "out": "sf", "mode": "dff", "clk": 0,
         "clr": (1, 0, 1)},
    ]
    d = {"w": w, "h": h, "inputs": {"d": P("B", 2), "en": P("B", 4)}, "globals": {"clk": 0, "set": 1, "lg": 2},
         "outputs": {"ef": P("T", 3), "la": P("T", 5), "sf": P("T", 4)}, "cells": cells}
    rng = random.Random(seed)
    steps = []
    for i in range(60):
        dv, en = rng.randint(0, 1), rng.randint(0, 1)
        lg = rng.randint(0, 1) << 2
        st = (1 << 1) if rng.random() < 0.1 else 0
        steps += [(lg | st, {"d": dv, "en": en}), (lg | st | 1, {"d": dv, "en": en})]
    return d, steps


def longshift(seed=3):
    """A shift register spread over the A3P030-sized array, so its nets need the long and very long lines."""
    w, h = A.A3P030
    P = pads(w, h)
    spots = [(4, 5), (21, 9), (37, 2), (53, 7), (60, 10), (42, 1), (30, 6)]
    cells, prev = [], "din"
    for i, s in enumerate(spots):
        cells.append({"name": f"r{i}", "at": s, "tt": 0xF0, "in": [prev, None, None], "out": f"r{i}", "mode": "dff", "clk": 0})
        prev = f"r{i}"
    d = {"w": w, "h": h, "inputs": {"din": P("L", 5)}, "globals": {"clk": 0}, "outputs": {prev: P("R", 6)}, "cells": cells}
    rng = random.Random(seed)
    steps = []
    for i in range(24):
        v = rng.randint(0, 1)
        steps += [(0, {"din": v}), (1, {"din": v})]
    return d, steps


def iomodes(seed=4):
    """I/O blocks: tristate (enable from the inward tile), open drain, inverted input, disabled input, pad-cell controls;
    input pin inversion in the logic cell."""
    w, h = 8, 6
    P = pads(w, h)
    cells = [
        {"name": "o_tri", "at": (2, 5), "tt": tt(lambda a, b, c: a ^ b), "in": ["a", "b", None], "out": "o_tri"},
        {"name": "e_tri", "at": (2, 4), "tt": tt(lambda a, b, c: a), "in": ["en", None, None], "out": "e_tri"},
        {"name": "o_od", "at": (4, 5), "tt": tt(lambda a, b, c: a & b), "in": ["a", "en", None], "out": "o_od"},
        {"name": "o_inv", "at": (6, 5), "tt": tt(lambda a, b, c: a & b), "in": ["a", "b", None], "out": "o_inv", "inv": [1, 0, 0]},
        {"name": "o_dis", "at": (7, 3), "tt": tt(lambda a, b, c: a | b), "in": ["dis", "en", None], "out": "o_dis"},
    ]
    d = {"w": w, "h": h,
         "inputs": {"a": P("B", 2), "b": P("B", 4), "en": P("L", 2), "dis": P("B", 6)},
         "outputs": {"o_tri": P("T", 2), "o_od": P("T", 4), "o_inv": P("T", 6), "o_dis": P("R", 3)},
         "io": {P("T", 2): {"oe_mode": "tri", "oe_net": "e_tri", "slow": 1},
                P("T", 4): {"oe_mode": "od", "pull": "up", "vtrip": 1},
                P("B", 2): {"inv_in": 1, "pull": "down"},
                P("B", 6): {"inp_dis": 1, "pull": "keeper"},
                P("T", 6): {"slow": 1, "vtrip": 1}},
         "cells": cells}
    rng = random.Random(seed)
    steps = [(0, {k: rng.randint(0, 1) for k in ("a", "b", "en", "dis")}) for _ in range(64)]
    return d, steps


def clkdiv(seed=5):
    """CCC-GL: a toggle flip-flop on global 0 divides the pin clock by 2; global 1 takes it internally and clocks
    a 2-bit counter; global 2 takes another internal net as an asynchronous clear."""
    w, h = 8, 6
    P = pads(w, h)
    F = A.Fabric(w, h)
    cells = [
        {"name": "t", "at": F.gint_tile(1), "tt": tt(lambda a, b, c: 1 - a), "in": ["t", None, None], "out": "t", "mode": "dff", "clk": 0},
        {"name": "c0", "at": (2, 2), "tt": tt(lambda a, b, c: 1 - a), "in": ["c0", None, None], "out": "c0", "mode": "dff", "clk": 1, "clr": (2, 0, 0)},
        {"name": "c1", "at": (2, 3), "tt": tt(lambda a, b, c: a ^ b), "in": ["c0", "c1", None], "out": "c1", "mode": "dff", "clk": 1, "clr": (2, 0, 0)},
        {"name": "rq", "at": (5, 1), "tt": tt(lambda a, b, c: a), "in": ["rin", None, None], "out": "rq"},
    ]
    d = {"w": w, "h": h, "inputs": {"rin": P("B", 5)}, "globals": {"clk": 0, "t": 1, "rq": 2}, "ccc": {1: "t", 2: "rq"},
         "outputs": {"c0": P("T", 2), "c1": P("T", 3), "t": P("T", 4)}, "cells": cells}
    rng = random.Random(seed)
    steps = []
    for i in range(48):
        r = 1 if (i % 17 == 16) else 0
        steps += [(0, {"rin": r}), (1, {"rin": r})]
    return d, steps


def all_tests():
    funcs = list(range(256))
    out = [(f"lut_{k:02d}", lut_sweep(funcs[k * 6:(k + 1) * 6])) for k in range((256 + 5) // 6)]
    out += [("counter4", counter4()), ("adder4", adder4()), ("seqmodes", seqmodes()), ("iomodes", iomodes()), ("clkdiv", clkdiv()),
            ("longshift", longshift())]
    return out
