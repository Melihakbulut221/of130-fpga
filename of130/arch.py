"""OF130 architecture: the single source of truth for the RTL generator, the router and the bitstream writer.

The fabric follows the public description of the ProASIC3 A3P030 core (ProASIC3 FPGA Fabric User's Guide, rev 4, ch. 1):
  * a sea of logic tiles, one 3-input logic cell each (any 3-input function, latch, D flip-flop, enable D flip-flop);
  * the clock and set/clear of a sequential tile come only from the global networks (6 globals on 30 k devices);
  * routing hierarchy: local lines to the 8 neighbours, long lines spanning 1, 2 and 4 tiles, very long lines
    (16 tiles horizontally, 12 vertically), global networks;
  * A3P030 core: VersaTiles at x = 3..66, y = 2..13 in the guide's array coordinates -> 64 x 12 = 768 tiles.
It is an independent design from that public description: not bitstream compatible, not affiliated with Microchip.

Differences (v0.1), all documented in docs/architecture.md:
  * configuration is held in a shift chain of flip-flops (the open SKY130 flow has no flash switch); a 0 bit everywhere
    is the safe empty configuration (every mux selects constant 0);
  * routing is uni-directional and mux based: each tile starts one segment per direction and span;
  * a logic-tile input sees its own output, the 8 neighbours, the segments that end on its tile and the 6 globals.
"""

DIRS = ["E", "W", "N", "S"]
STEP = {"E": (1, 0), "W": (-1, 0), "N": (0, 1), "S": (0, -1)}
OPP = {"E": "W", "W": "E", "N": "S", "S": "N"}
SPANS = {"E": [1, 2, 4, 16], "W": [1, 2, 4, 16], "N": [1, 2, 4, 12], "S": [1, 2, 4, 12]}
NG = 6                       # global networks (A3P030: six chip globals)
NB = [("W", -1, 0), ("E", 1, 0), ("S", 0, -1), ("N", 0, 1), ("SW", -1, -1), ("SE", 1, -1), ("NW", -1, 1), ("NE", 1, 1)]

A3P030 = (64, 12)            # target array (columns, rows)

# I/O block, one per pad position, 8 configuration bits (from bit 0 up)
IOB_FIELDS = [("oe_mode", 2), ("pull", 2), ("slow", 1), ("vtrip", 1), ("inp_dis", 1), ("inv_in", 1)]
OE_MODES = {"in": 0, "out": 1, "tri": 2, "od": 3}      # input only, output, tristate (enable from the inward tile), open drain
PULLS = {"none": 0, "up": 1, "down": 2, "keeper": 3}
IOB_BITS = 8
# CCC-GL: each global network takes its global pin, an internal net (the output of a fixed tile) or 0
CCC_SEL = {"pad": 0, "int": 1, "zero": 2}
CCC_BITS = 2
# JTAG
IR_LEN = 4
IR = {"IDCODE": 0b0001, "ISC_ENABLE": 0b1000, "ISC_DISABLE": 0b1001, "CFG_SHIFT": 0b1010, "BYPASS": 0b1111}
IDCODE = (0x1 << 28) | (0x0130 << 12) | (0x000 << 1) | 1     # version 1, part 0x0130, no JEDEC manufacturer id


def bus_width(d):
    return sum(SPANS[d])


def bus_off(d, s):
    """Offset of span s in the bus that travels in direction d.
    out[off + 0] = segment started by this tile; out[off + i] = in[off + i - 1] (i >= 1);
    in[off + s - 1] = the segment that ends on this tile (it has travelled s tiles)."""
    o = 0
    for t in SPANS[d]:
        if t == s:
            return o
        o += t
    raise KeyError(s)


def ends():
    """The segment ends seen by a tile, in mux order: (direction of travel, span)."""
    return [(d, s) for d in DIRS for s in SPANS[d]]


def drivers():
    """The segments a tile starts, in config order."""
    return [(d, s) for d in DIRS for s in SPANS[d]]


def imux_sources():
    """Inputs of a logic-cell input mux, index = select value."""
    return [("zero",), ("self",)] + [("nb", n[0]) for n in NB] + [("end", d, s) for d, s in ends()] + [("g", i) for i in range(NG)]


def dmux_sources(d):
    """Inputs of the mux that drives the segment a tile starts in direction d (no U-turns)."""
    return [("zero",), ("f",)] + [("end", e, s) for e, s in ends() if e != OPP[d]]


def bits_for(n):
    b = 0
    while (1 << b) < n:
        b += 1
    return b


IMUX_BITS = bits_for(len(imux_sources()))
DMUX_BITS = {d: bits_for(len(dmux_sources(d))) for d in DIRS}
MODES = {"comb": 0, "dff": 1, "latch": 2, "edff": 3}
LEAF = {"0": 0, "1": 1, "x3": 2, "nx3": 3}


def tile_fields():
    """Config fields of a tile: (name, width), from cfg[0] upwards."""
    f = [(f"leaf{j}", 2) for j in range(4)]
    f += [(f"inv{k}", 1) for k in range(3)]
    f += [("mode", 2), ("clk", 3), ("clr_en", 1), ("clr", 3), ("clr_inv", 1), ("clr_set", 1)]
    f += [(f"imux{k}", IMUX_BITS) for k in range(3)]
    f += [(f"drv_{d}{s}", DMUX_BITS[d]) for d, s in drivers()]
    return f


def iob_layout():
    lay, o = {}, 0
    for name, w in IOB_FIELDS:
        lay[name] = (o, w)
        o += w
    assert o == IOB_BITS
    return lay


IOB_LAYOUT = iob_layout()


def tile_layout():
    lay, o = {}, 0
    for name, w in tile_fields():
        lay[name] = (o, w)
        o += w
    return lay, o


TILE_LAYOUT, TILE_BITS = tile_layout()


class Fabric:
    """Geometry of a W x H array: pads, neighbours, chain order.

    Configuration chain, from TDI: the tiles in raster order from (0, 0) (TILE_BITS each), then one I/O block per pad
    (IOB_BITS each), then the CCC-GL selects (CCC_BITS per global)."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        # pads: bottom x = 0..w-1, top, left y = 0..h-1, right
        self.pads = [("B", x) for x in range(w)] + [("T", x) for x in range(w)] + [("L", y) for y in range(h)] + [("R", y) for y in range(h)]
        self.pad_index = {p: i for i, p in enumerate(self.pads)}
        self.npads = len(self.pads)
        self.ntiles = w * h
        self.iob_base = self.ntiles * TILE_BITS
        self.ccc_base = self.iob_base + self.npads * IOB_BITS
        self.chain_bits = self.ccc_base + NG * CCC_BITS

    def inside(self, x, y):
        return 0 <= x < self.w and 0 <= y < self.h

    def off_array_pad(self, x, y):
        """Pad seen at an off-array neighbour position, or None (corners)."""
        if 0 <= y < self.h and x < 0:
            return self.pad_index[("L", y)]
        if 0 <= y < self.h and x >= self.w:
            return self.pad_index[("R", y)]
        if 0 <= x < self.w and y < 0:
            return self.pad_index[("B", x)]
        if 0 <= x < self.w and y >= self.h:
            return self.pad_index[("T", x)]
        return None

    def pad_tile(self, p):
        """The tile next to pad p (its logic cell drives the pad output)."""
        side, k = self.pads[p]
        return {"B": (k, 0), "T": (k, self.h - 1), "L": (0, k), "R": (self.w - 1, k)}[side]

    def oe_tile(self, p):
        """The tile one step further in: its cell drives the pad's output enable in tristate mode."""
        side, k = self.pads[p]
        return {"B": (k, 1), "T": (k, self.h - 2), "L": (1, k), "R": (self.w - 2, k)}[side]

    def gint_tile(self, g):
        """The tile whose output a global network can take as its internal source (CCC-GL)."""
        return (self.w // 2 - 1 + g % 2, self.h // 2 - 1 + g // 2)

    def tile_index(self, x, y):
        """Position of tile (x, y) in the configuration chain (raster order, row 0 first)."""
        return y * self.w + x
