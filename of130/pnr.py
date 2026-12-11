"""Place-checked routing and bitstream writing for OF130.

A design is a dict:
  w, h            fabric size
  inputs          {net: pad}       pad index (see arch.Fabric.pads); a buffer cell is put on the tile next to the pad
  outputs         {net: pad}       a buffer cell on the tile next to the pad drives it (unless the driver sits there)
  globals         {net: g}         nets carried by global network g: from global pin g, or from an internal net (ccc)
  io              {pad: {...}}     I/O block settings: oe_mode in|out|tri|od, oe_net (tri), pull, slow, vtrip, inp_dis,
                                   inv_in; inputs default to "in", outputs to "out"
  ccc             {g: net}         global g takes the internal net `net` (a buffer is placed on the CCC-GL tile)
  cells           list of {name, at: (x, y), tt: 0..255, in: [net|None]*3, out: net,
                                mode: comb|dff|latch|edff, clk: g, clr: None | (g, inv, set)}
Truth-table index: x1 * 4 + x2 * 2 + x3 (pin values after the optional inversion, which these tools leave off).
"""
import heapq

from . import arch as A


class PnrError(Exception):
    pass


def leaves(tt):
    out = []
    for j in range(4):
        t0, t1 = (tt >> (2 * j)) & 1, (tt >> (2 * j + 1)) & 1
        out.append({(0, 0): 0, (1, 1): 1, (0, 1): 2, (1, 0): 3}[(t0, t1)])
    return out


def _buffer(cells, used, src, at, net_in, net_out, why):
    if at in used:
        raise PnrError(f"{why} needs tile {at} for its buffer, used by {used[at]}")
    b = {"name": f"buf_{net_out}", "at": at, "tt": 0xF0, "in": [net_in, None, None], "out": net_out, "mode": "comb"}
    cells.append(b)
    used[at] = b["name"]
    src[net_out] = ("F",) + at


def io_settings(design):
    """Complete I/O block settings per used pad."""
    io = {}
    for net, p in design.get("inputs", {}).items():
        io[p] = {"oe_mode": "in"}
    for net, p in design.get("outputs", {}).items():
        io[p] = {"oe_mode": "out"}
    for p, v in design.get("io", {}).items():
        io.setdefault(p, {}).update(v)
    return io


def expand(design):
    """Add pad, tristate-enable and CCC buffers; returns (F, cells, io, src) with src[net] = source node."""
    F = A.Fabric(design["w"], design["h"])
    cells = [dict(c) for c in design["cells"]]
    used = {tuple(c["at"]): c["name"] for c in cells}
    src = {}
    for c in cells:
        x, y = c["at"]
        if not F.inside(x, y):
            raise PnrError(f"{c['name']} outside the array")
        src[c["out"]] = ("F", x, y)
    ccc = design.get("ccc", {})
    for net, g in design.get("globals", {}).items():
        src[net] = ("G", g)
    for net, p in design.get("inputs", {}).items():
        _buffer(cells, used, src, F.pad_tile(p), f"__pad{p}", net, f"input pad {p}")
        src[f"__pad{p}"] = ("P", p)
    io = io_settings(design)
    for net, p in design.get("outputs", {}).items():
        t = F.pad_tile(p)
        if src.get(net) == ("F",) + t:
            continue
        _buffer(cells, used, src, t, net, f"__opad{p}", f"output pad {p}")
    for p, v in io.items():
        if v.get("oe_mode") == "tri":
            t = F.oe_tile(p)
            if src.get(v["oe_net"]) != ("F",) + t:
                _buffer(cells, used, src, t, v["oe_net"], f"__oe{p}", f"tristate enable of pad {p}")
    for g, net in ccc.items():
        t = F.gint_tile(g)
        drv = [c for c in cells if c["out"] == net]
        if not drv:
            raise PnrError(f"internal global {g}: no cell drives {net}")
        at = tuple(drv[0]["at"])
        if at != t:
            # `net` itself is carried by the global, so the buffer reads the driving cell directly
            src[f"__raw_{net}"] = ("F",) + at
            _buffer(cells, used, src, t, f"__raw_{net}", f"__gint{g}", f"internal global {g}")
    return F, cells, io, src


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


def _pos(node):
    if node[0] in ("F", "I", "S"):
        return node[1], node[2]
    return None


def route(F, cells, src, seed=0, iters=60):
    """Negotiated-congestion routing (PathFinder): every net is routed as a tree with A*, segments may be shared
    while the costs of shared and historically congested segments rise, until no segment carries two nets."""
    fan = graph(F)
    nets = {}
    for c in cells:
        for k, n in enumerate(c["in"]):
            if n is None:
                continue
            if n not in src:
                raise PnrError(f"net {n} (input {k} of {c['name']}) has no driver")
            nets.setdefault(n, []).append(("I",) + tuple(c["at"]) + (k,))
    order = sorted(nets, key=lambda n: (-len(nets[n]), n))
    occ, hist = {}, {}
    trees = {}
    pres = 0.5
    for it in range(iters):
        for net in order:
            # rip up
            for v in trees.get(net, {}):
                if v[0] == "S":
                    occ[v] -= 1
            root = src[net]
            tree = {root: None}
            rp = _pos(root)
            sinks = sorted(nets[net], key=lambda t: (abs(t[1] - rp[0]) + abs(t[2] - rp[1])) if rp else 0)
            for sink in sinks:
                tx, ty = sink[1], sink[2]
                h = lambda v: ((abs(v[1] - tx) + abs(v[2] - ty)) / 16.0) if v[0] in ("F", "S", "I") else 0.0
                dist = {v: 0.0 for v in tree}
                prev = {}
                heap = [(h(v), 0.0, v) for v in tree]
                heapq.heapify(heap)
                done = set()
                hit = False
                while heap:
                    _, d, u = heapq.heappop(heap)
                    if u in done:
                        continue
                    done.add(u)
                    if u == sink:
                        hit = True
                        break
                    for v, sl in fan.get(u, ()):
                        if v[0] == "I":
                            if v != sink:
                                continue
                            cost = 0.0
                        else:
                            o = occ.get(v, 0)
                            cost = (1.0 + hist.get(v, 0.0)) * (1.0 + pres * o)
                        nd = d + cost
                        if nd < dist.get(v, 1e18):
                            dist[v] = nd
                            prev[v] = (u, sl)
                            heapq.heappush(heap, (nd + h(v), nd, v))
                if not hit:
                    raise PnrError(f"routing failed: net {net} cannot reach {sink}")
                v = sink
                while v not in tree:
                    u, sl = prev[v]
                    tree[v] = sl
                    v = u
            for v in tree:
                if v[0] == "S":
                    occ[v] = occ.get(v, 0) + 1
            trees[net] = tree
        over = [v for v, o in occ.items() if o > 1]
        if not over:
            sel = {}
            for net, tree in trees.items():
                for v, sl in tree.items():
                    if sl is not None:
                        sel[v] = sl
            used = sum(1 for v, o in occ.items() if o > 0)
            return sel, {"attempts": it + 1, "segments": used, "nets": len(nets)}
        for v in over:
            hist[v] = hist.get(v, 0.0) + 0.5 * (occ[v] - 1)
        pres *= 1.6
    raise PnrError(f"routing failed: {len(over)} segments still shared after {iters} iterations")


def bitstream(F, cells, io, ccc, sel):
    """Chain bits in shift order (first bit shifted in first)."""
    R = [0] * F.chain_bits

    def put(x, y, name, val):
        o, w = A.TILE_LAYOUT[name]
        assert 0 <= val < (1 << w), (name, val)
        base = F.tile_index(x, y) * A.TILE_BITS + o
        for i in range(w):
            R[base + i] = (val >> i) & 1

    for c in cells:
        x, y = c["at"]
        for j, lv in enumerate(leaves(c["tt"])):
            put(x, y, f"leaf{j}", lv)
        for k, inv in enumerate(c.get("inv", [0, 0, 0])):
            put(x, y, f"inv{k}", inv)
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
    enc = {"oe_mode": A.OE_MODES, "pull": A.PULLS}
    for p, v in io.items():
        for name, (o, w) in A.IOB_LAYOUT.items():
            val = v.get(name, 0)
            val = enc[name][val] if name in enc and isinstance(val, str) else int(val)
            for i in range(w):
                R[F.iob_base + p * A.IOB_BITS + o + i] = (val >> i) & 1
    for g in range(A.NG):
        val = A.CCC_SEL["int"] if g in ccc else A.CCC_SEL["pad"]
        for i in range(A.CCC_BITS):
            R[F.ccc_base + g * A.CCC_BITS + i] = (val >> i) & 1
    return list(reversed(R))


def place_route(design, seed=0):
    """Expand, route and write the bitstream; returns (F, cells, io, bits, stats, sel)."""
    F, cells, io, src = expand(design)
    sel, stats = route(F, cells, src, seed)
    bits = bitstream(F, cells, io, design.get("ccc", {}), sel)
    stats["cells"] = len(cells)
    stats["chain_bits"] = len(bits)
    return F, cells, io, bits, stats, sel


def build(design, seed=0):
    return place_route(design, seed)[:5]
