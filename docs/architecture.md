# OF130 architecture (v0.1)

OF130 is an open logic fabric for SKY130. Its organisation follows the **public** description of a 130 nm
flash FPGA core (the A3P030-class device in the *ProASIC3 FPGA Fabric User's Guide*, rev. 4, chapter 1).
It is an independent design written from that text: it is **not** bitstream compatible, it does not reuse
any proprietary netlist, layout or bitstream format, and it is not affiliated with or endorsed by Microchip.

## What the public guide says (and what OF130 keeps)

| Public description (guide, ch. 1) | OF130 v0.1 |
|---|---|
| Sea of logic tiles; each tile has 4 inputs and implements any 3-input function, a latch with clear or set, a D flip-flop with clear or set, or an enable D flip-flop | Same four modes (`mode` = comb, dff, latch, edff); the function is a 2:1 mux tree whose 4 leaves are 0, 1, x3 or ~x3, which covers all 256 functions of 3 inputs |
| Tile inputs can be inverted | `inv0..2` (one bit per input) |
| The clock and set/clear of a sequential tile come only from the global networks | `clk` and `clr` select one of the 6 globals; `clr_inv`, `clr_set` choose polarity and set vs clear |
| Enable flip-flop: the 4th input is the enable | In `edff` mode, input x1 is the enable, the function of (x1, x2, x3) is the D input |
| Ultra-fast local lines: a tile output reaches every input of the 8 surrounding tiles | Each input mux sees the 8 neighbours (pads sit at the off-array neighbour positions) and the tile's own output |
| Efficient long lines spanning 1, 2 and 4 tiles, horizontal and vertical | One segment of span 1, 2, 4 per direction (E, W, N, S) starts at every tile |
| Very long lines: ±16 tiles horizontally, ±12 vertically | One segment of span 16 (E, W) and 12 (N, S) per tile |
| Global networks: 6 chip globals on 30 k devices | 6 globals (`gin[5:0]`), reachable by every tile input |
| A3P030 core: tiles at x = 3..66, y = 2..13 (array coordinates, Table 1-2) | 64 x 12 = 768 tiles (`of130_fabric_64x12`) |
| Flash switch: two transistors sharing one floating gate; live at power-up, non-volatile | **Not available in the open SKY130 flow.** OF130 holds the configuration in a shift chain of flip-flops (volatile). |

## Configuration

* Each tile has 101 configuration bits (table below). The fabric chains the tiles in raster order from (0, 0)
  and appends one output-enable bit per pad: 4,876 bits for 8 x 6, 77,720 bits for 64 x 12.
* While `cfg_en` is high the chain shifts on `cfg_clk`, every flip-flop is held clear, and every tile output
  and segment driver is forced to 0, so a half-loaded configuration cannot form a loop.
* An all-zero configuration is the empty device: every mux selects constant 0.
* The chain can be read back: shifting a stream in pushes the loaded one out of `cfg_out`, first bit first.

| bits | field | meaning |
|---|---|---|
| 0–7 | `leaf0..3` (2 bits each) | 0 → 0, 1 → 1, 2 → x3, 3 → ~x3; leaf j is selected by (x1, x2) = j |
| 8–10 | `inv0..2` | invert input x1, x2, x3 |
| 11–12 | `mode` | 0 comb, 1 D flip-flop, 2 latch, 3 enable D flip-flop |
| 13–15 | `clk` | global used as clock (latch: as gate) |
| 16–21 | `clr_en`, `clr` (3), `clr_inv`, `clr_set` | asynchronous clear / set from a global |
| 22–36 | `imux0..2` (5 bits each) | input source: 0 const 0, 1 own output, 2–9 neighbours W E S N SW SE NW NE, 10–25 segment ends (E1 E2 E4 E16 W1 W2 W4 W16 N1 N2 N4 N12 S1 S2 S4 S12), 26–31 globals |
| 37–100 | `drv_<dir><span>` (4 bits each, 16 drivers) | source of the segment this tile starts: 0 const 0, 1 own output, then every segment end except those travelling the opposite way |

## Routing model

Segments are uni-directional. A segment of span *s* started by tile (x, y) in direction E travels on the
`e_*` bus through tiles x+1 … x+s and ends at x+s, where an input mux or a segment driver of that tile can
pick it up. Segments can be chained (a driver can take any arriving segment end), which is how a net turns
a corner or goes further than 16 tiles.

## Tools

* `of130/arch.py` — the single description of the tile (sources, config layout, geometry).
* `of130/gen_rtl.py` — writes `rtl/of130_tile.v` and `rtl/of130_fabric_<W>x<H>.v` from it.
* `of130/pnr.py` — checks hand placement, routes with a breadth-first maze router over the routing graph,
  writes the bitstream.
* `of130/golden.py` — an independent cycle model of the netlist; its output vectors are what the RTL must reproduce.
* `of130/designs.py` — the test designs.

## Not in v0.1 (yet)

RAM blocks (none on the 30 k device either), PLL/CCC, FlashROM, I/O banks and standards, JTAG/ISP and the
AES/FlashLock security block, a synthesis + automatic placement front end, timing model.
