# OF130 architecture (v0.2)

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
| Global networks: 6 chip globals on 30 k devices, "accessible from external pins or internal logic" | 6 globals, reachable by every tile input; each takes its global pin, an internal net or 0 (CCC-GL select) |
| 10 k–30 k devices have simplified CCCs (CCC-GL) and no PLL (guide ch. 3: "the west CCC contains a PLL core (except in 10 k through 30 k devices)") | CCC-GL: a 2-bit source select per global; no PLL, as on the A3P030 |
| No RAM blocks on 30 k devices (guide ch. 1: "30 k gate and smaller device densities do not support SRAM or FIFO") | none |
| ISP and configuration over JTAG (IEEE 1532 / 1149.1) | JTAG TAP: IDCODE, BYPASS, ISC_ENABLE, ISC_DISABLE, CFG_SHIFT (own encodings, not the commercial ones) |
| I/O: banks, LVTTL / LVCMOS standards, drive, slew, pull-up/down, tristate and open drain outputs | one I/O block per pad position: output modes in / out / tristate / open drain, pull none / up / down / keeper, slow slew, input trip point select, input disable, input inversion; the standard itself is a pad-cell and bank-voltage choice, so the core drives those controls to its pins |
| A3P030 core: tiles at x = 3..66, y = 2..13 (array coordinates, Table 1-2) | 64 x 12 = 768 tiles (`of130_fabric_64x12`) |
| Flash switch: two transistors sharing one floating gate; live at power-up, non-volatile | **Not available in the open SKY130 flow.** OF130 holds the configuration in a shift chain of flip-flops (volatile). |

## Configuration

* Chain from TDI: the tiles in raster order from (0, 0) (101 bits each), then one I/O block per pad position
  (8 bits each), then the 6 CCC-GL selects (2 bits each): 5,084 bits for 8 x 6, 78,796 bits for 64 x 12.
* JTAG sequence: ISC_ENABLE (sets hold), CFG_SHIFT + Shift-DR (one bit per TCK), ISC_DISABLE (the device runs).
  While hold is set every tile flip-flop is clear, every tile output and segment driver is 0, every global is 0
  and every pad output is disabled, so a half-loaded configuration cannot form a loop or drive a pin.
* An all-zero configuration is the empty device: every mux selects constant 0.
* The chain can be read back: shifting a stream in pushes the loaded one out of TDO, first bit first.
* IDCODE 0x10130001: version 1, part 0x0130, no JEDEC manufacturer code (none is assigned to this project).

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

## I/O block (8 bits per pad position)

| bits | field | meaning |
|---|---|---|
| 0–1 | `oe_mode` | 0 input only, 1 output, 2 tristate (enable = output of the tile one step further in), 3 open drain (drives 0 only) |
| 2–3 | `pull` | 0 none, 1 pull-up, 2 pull-down, 3 keeper (both weak) → `pad_pu`, `pad_pd` |
| 4 | `slow` | slow slew → `pad_slow` |
| 5 | `vtrip` | input trip point select (LVTTL vs CMOS thresholds) → `pad_vtrip` |
| 6 | `inp_dis` | input disabled: the array sees 0 → `pad_inp_dis` |
| 7 | `inv_in` | the input is inverted before the array |

The core's pad signals (`pad_in`, `pad_out`, `pad_oe` and the five controls) are named after the controls of the
SKY130 GPIO cell (`sky130_fd_io__gpiov2`: OUT, OE_N, DM, SLOW, VTRIP_SEL, INP_DIS); the pad ring maps them onto it.

## Pad ring (`of130/gen_chip.py`, `rtl/of130_chip_WxH.v`)

The padded chip puts one `sky130_ef_io__gpiov2_pad_wrapped` on every I/O block, five on JTAG and six on the
global pins, plus 3.3 V / 1.8 V supply pads. The I/O block controls become the pad's drive mode (DM) and output.
The DM table was checked on the PDK's own pad model (`tb/tb_padcell.v`):

| I/O block | DM | OUT | OE_N | pad |
|---|---|---|---|---|
| output, tristate (enabled), open drain (driving 0) | 110 strong | data | 0 | push-pull |
| keeper (`pu` and `pd`) | 111 weak | the pad's own input | 0 | weak driver that holds the last level |
| pull-up | 010 | 1 | 0 | resistive pull-up (about 5 kΩ) |
| pull-down | 011 | 0 | 0 | resistive pull-down (about 5 kΩ) |
| input, tristate (disabled) | 001 | – | 1 | input only |

`SLOW` and `VTRIP_SEL` go straight through. `INP_DIS` comes from the I/O block, except on a keeper pad: the keeper
senses the pin through the pad's input buffer, so that buffer stays on there and the input is blocked inside the
core (found by the floating-pin test, where a keeper with its input disabled always pulled low).

JTAG pads: TCK input, TMS / TDI / TRST_N with pull-ups (IEEE 1149.1), TDO push-pull. TDO is driven at all times:
the core has no TDO enable, so it is not tri-stated outside Shift-DR / Shift-IR as 1149.1 asks. The global pins are
plain inputs.

Layout: every I/O block pad sits opposite the middle of its tile; supply pads (one VDDIO / VSSIO pair per 16 signal
pads, one or two VCCD / VSSD pairs, VDDA on the north side, VSSA on the south side) and the JTAG / global pads fill
the gaps, with at least 10 µm between two signal pads and 12 µm next to a supply pad. The core ring (met4 / met5)
is strapped to the core-side met3 pins of the VCCD / VSSD pads. TCK crosses two pads and the core's clock tree, so
JTAG runs at up to 10 MHz on the padded chip.

`tools/sim_chip.sh` runs all 8 x 6 tests through the chip's bond pads with the PDK pad models (Icarus): JTAG load
and read-back, the DM / SLOW / VTRIP / INP_DIS of every pad, the vectors at the pins and, for every pull-up,
pull-down and keeper pin, what it settles to when nothing drives it.

## Front end (Verilog to bitstream)

`of130/frontend.py`: yosys `synth`, `dfflegalize` to the flip-flop kinds the tile has, `abc -lut 3`; packing
(a LUT that only feeds a flip-flop's D input shares its tile); clocks and asynchronous set/clear nets become
global networks (from their pins, or through the CCC-GL from a fixed tile when they are generated inside);
simulated-annealing placement of cells and I/O ports; PathFinder routing (negotiated congestion); bitstream;
static timing. Every design is checked three ways: the source RTL in Icarus, the packed netlist in the reference
model and the configured device RTL loaded through JTAG must give the same outputs on every step.

## Timing model

`of130/timing.py` reads the delay classes of the signed-off tile measured by OpenSTA on its routed netlist and
parasitics (`flow/tile/arcs.tcl`): a segment passing a tile, a segment end driving a new segment, a cell input to
the cell output and to the segments it starts, the user flip-flop's clock-to-output and setup. It propagates
arrival times over the routed design and gives the minimum clock period and the worst pad-to-pad delay at the
tt, ss and ff corners.

## Tools

* `of130/arch.py` — the single description of the tile (sources, config layout, geometry).
* `of130/gen_rtl.py` — writes `rtl/of130_tile.v` and `rtl/of130_fabric_<W>x<H>.v` from it.
* `of130/pnr.py` — checks placement, adds pad / tristate / CCC buffers, routes with PathFinder, writes the bitstream.
* `of130/frontend.py`, `of130/timing.py` — see above.
* `of130/golden.py` — an independent cycle model of the netlist; its output vectors are what the RTL must reproduce.
* `of130/designs.py` — the test designs.

## What is deliberately not there

* Flash configuration cells: the open SKY130 flow has no flash device; the configuration is volatile (flip-flops)
  and must be loaded after power-up, like an SRAM FPGA.
* PLL and RAM blocks: the A3P030 has neither (see the table above).
* FlashROM, AES decryption and FlashLock: these are security and storage features of the commercial part; they
  are not reproduced.
