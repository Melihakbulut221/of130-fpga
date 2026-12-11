"""Place-checked routing and bitstream writing for OF130.

A design is a dict:
  w, h            fabric size
  inputs          {net: pad}       pad index (see arch.Fabric.pads); a buffer cell is put on the tile next to the pad
  outputs         {net: pad}       a buffer cell on the tile next to the pad drives it (unless the driver sits there)
  globals         {net: g}         nets carried by global network g (driven from the gin pins)
  cells           list of {name, at: (x, y), tt: 0..255, in: [net|None]*3, out: net,
                                mode: comb|dff|latch|edff, clk: g, clr: None | (g, inv, set)}
Truth-table index: x1 * 4 + x2 * 2 + x3 (pin values after the optional inversion, which these tools leave off).
"""
import random
from collections import deque

from . import arch as A


class PnrError(Exception):
    pass


def leaves(tt):
    out = []
    for j in range(4):
        t0, t1 = (tt >> (2 * j)) & 1, (tt >> (2 * j + 1)) & 1
        out.append({(0, 0): 0, (1, 1): 1, (0, 1): 2, (1, 0): 3}[(t0, t1)])
    return out


def expand(design):
    """Add pad buffers; returns (cells, pad_oe set, net -> source node)."""
    F = A.Fabric(design["w"], design["h"])
    cells = [dict(c) for c in design["cells"]]
    used = {tuple(c["at"]): c["name"] for c in cells}
    src = {}
    for c in cells:
        x, y = c["at"]
        if not F.inside(x, y):
            raise PnrError(f"{c['name']} outside the array")
        src[c["out"]] = ("F", x, y)
    for net, g in design.get("globals", {}).items():
        src[net] = ("G", g)
    for net, p in design.get("inputs", {}).items():
        t = F.pad_tile(p)
        if t in used:
            raise PnrError(f"input pad {p} needs tile {t} for its buffer, used by {used[t]}")
        b = {"name": f"ibuf_{net}", "at": t, "tt": 0xF0, "in": [f"__pad{p}", None, None], "out": net, "mode": "comb"}
        cells.append(b)
        used[t] = b["name"]
        src[net] = ("F",) + t
        src[f"__pad{p}"] = ("P", p)
    oe = set()
    for net, p in design.get("outputs", {}).items():
        t = F.pad_tile(p)
        oe.add(p)
        if src.get(net) == ("F",) + t:
            continue
        if t in used:
            raise PnrError(f"output pad {p} needs tile {t} for its buffer, used by {used[t]}")
        b = {"name": f"obuf_{net}_{p}", "at": t, "tt": 0xF0, "in": [net, None, None], "out": f"__opad{p}", "mode": "comb"}
        cells.append(b)
        used[t] = b["name"]
        src[b["out"]] = ("F",) + t
    return F, cells, oe, src


def graph(F):
    """fanout[src node] = [(dst node, select)]; dst is a segment ("S", x, y, d, s) or a pin ("I", x, y, k)."""
    fan = {}

    def add(s, d, sel):
        if s is not None:
            fan.setdefault(s, []).append((d, sel))

    def end_node(x, y, d, s):
        dx, dy = A.STEP[d]
        sx, sy = x - s * dx, y - s * dy
        return ("S", sx, sy, d, s) if F.inside(sx, sy) else None

    for y in range(F.h):
        for x in range(F.w):
            for k in range(3):
                for sel, src in enumerate(A.imux_sources()):
                    if src[0] == "self":
                        add(("F", x, y), ("I", x, y, k), sel)
                    elif src[0] == "nb":
                        _, dx, dy = A.NB[[n[0] for n in A.NB].index(src[1])]
                        if F.inside(x + dx, y + dy):
                            add(("F", x + dx, y + dy), ("I", x, y, k), sel)
                        else:
                            p = F.off_array_pad(x + dx, y + dy)
                            if p is not None:
                                add(("P", p), ("I", x, y, k), sel)
                    elif src[0] == "end":
                        add(end_node(x, y, src[1], src[2]), ("I", x, y, k), sel)
                    elif src[0] == "g":
                        add(("G", src[1]), ("I", x, y, k), sel)
            for d, s in A.drivers():
                dx, dy = A.STEP[d]
                if not F.inside(x + s * dx, y + s * dy):
                    continue              # a segment that would end outside the array is never used
                node = ("S", x, y, d, s)
                for sel, src in enumerate(A.dmux_sources(d)):
                    if src[0] == "f":
                        add(("F", x, y), node, sel)
                    elif src[0] == "end":
                        add(end_node(x, y, src[1], src[2]), node, sel)
    return fan


def route(F, cells, src, seed=0, tries=40):
    fan = graph(F)
    nets = {}
    for c in cells:
        for k, n in enumerate(c["in"]):
            if n is None:
                continue
            if n not in src:
                raise PnrError(f"net {n} (input {k} of {c['name']}) has no driver")
            nets.setdefault(n, []).append(("I",) + tuple(c["at"]) + (k,))
    order = sorted(nets, key=lambda n: -len(nets[n]))
    rng = random.Random(seed)
    for attempt in range(tries):
        owner, sel, ok, fail = {}, {}, True, None
        for net in order:
            tree = {src[net]}
            for sink in nets[net]:
                prev = {n: None for n in tree}
                q = deque(tree)
                hit = False
                while q and not hit:
                    u = q.popleft()
                    for v, s in fan.get(u, []):
                        if v in prev:
                            continue
                        if v[0] == "I" and v != sink:
                            continue
                        if v[0] == "S" and owner.get(v, net) != net:
                            continue
                        prev[v] = (u, s)
                        if v == sink:
                            hit = True
                            break
                        q.append(v)
                if not hit:
                    ok, fail = False, (net, sink)
                    break
                v = sink
                while v not in tree:
                    u, s = prev[v]
                    sel[v] = s
                    owner[v] = net
                    tree.add(v)
                    v = u
            if not ok:
                break
        if ok:
            used = sum(1 for v in owner if v[0] == "S")
            return sel, {"attempts": attempt + 1, "segments": used, "nets": len(nets)}
        # move the failed net to the front and shuffle the rest a little
        order.remove(fail[0])
        rest = order[:]
        rng.shuffle(rest)
        order = [fail[0]] + rest
    raise PnrError(f"routing failed: net {fail[0]} to {fail[1]}")


def bitstream(F, cells, oe, sel):
    """Chain bits in shift order (first bit shifted in first)."""
    R = [0] * F.chain_bits
    tiles = {}

    def put(x, y, name, val):
        o, w = A.TILE_LAYOUT[name]
        assert 0 <= val < (1 << w), (name, val)
        base = F.tile_index(x, y) * A.TILE_BITS + o
        for i in range(w):
            R[base + i] = (val >> i) & 1

    for c in cells:
        x, y = c["at"]
        tiles[(x, y)] = c
        for j, lv in enumerate(leaves(c["tt"])):
            put(x, y, f"leaf{j}", lv)
        put(x, y, "mode", A.MODES[c.get("mode", "comb")])
        if c.get("mode", "comb") != "comb":
            put(x, y, "clk", c["clk"])
        if c.get("clr"):
            g, inv, st = c["clr"]
            put(x, y, "clr_en", 1)
            put(x, y, "clr", g)
            put(x, y, "clr_inv", inv)
            put(x, y, "clr_set", st)
    for node, s in sel.items():
        if node[0] == "I":
            _, x, y, k = node
            put(x, y, f"imux{k}", s)
        elif node[0] == "S":
            _, x, y, d, sp = node
            put(x, y, f"drv_{d}{sp}", s)
    for p in oe:
        R[F.ntiles * A.TILE_BITS + p] = 1
    return list(reversed(R))


def build(design, seed=0):
    F, cells, oe, src = expand(design)
    sel, stats = route(F, cells, src, seed)
    bits = bitstream(F, cells, oe, sel)
    stats["cells"] = len(cells)
    stats["chain_bits"] = len(bits)
    return F, cells, bits, stats
