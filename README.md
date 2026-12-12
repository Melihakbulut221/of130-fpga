# OF130 — an open 130 nm FPGA fabric on SKY130

OF130 is a fully open FPGA logic fabric for the SkyWater SKY130 130 nm process: RTL generator, a small
place-and-route + bitstream tool, test designs, simulation and a LibreLane RTL-to-GDS flow for the logic tile,
all running on GitHub Actions.

Its organisation follows the **public** description of a 130 nm flash FPGA core of the size of the
A3P030 (768 logic tiles, 6 globals, local / long / very long routing), taken from the
*ProASIC3 FPGA Fabric User's Guide* (rev. 4). It is an **independent design** written from that public text.
It is not bitstream compatible with any commercial device, uses no proprietary netlist, layout or bitstream
information, and is not affiliated with or endorsed by Microchip Technology. ProASIC, IGLOO and VersaTile are
trademarks of their owner and are used here only to name the public document this work was compared with.

## Status (v0.2)

| | |
|---|---|
| Logic tile | 3-input cell (all 256 functions), D flip-flop, latch, enable D flip-flop, async set/clear from globals; 101 config bits |
| Routing | 8-neighbour local lines, segments of span 1/2/4 and 16 (E-W) / 12 (N-S) from every tile, 6 globals |
| Device | 64 x 12 = 768 tiles (A3P030-sized) with 152 I/O blocks, CCC-GL on the 6 globals, JTAG TAP; 8 x 6 for quick tests |
| Configuration | JTAG (IDCODE 0x10130001, ISC_ENABLE / CFG_SHIFT / ISC_DISABLE) into a flip-flop chain with read-back: 78,796 bits (SKY130 has no flash switch in the open flow) |
| I/O block | output / tristate / open drain / input, pull-up / pull-down / keeper, slow slew, input trip point, input disable, input inversion (8 bits per pad) |
| Front end | Verilog → yosys (LUT3 + flip-flop mapping) → packing → simulated-annealing placement → PathFinder routing → bitstream → static timing (`of130/frontend.py`) |
| Verification | 56 runs of 49 hand-placed tests (Verilator, 7 also in Icarus), each loaded through JTAG and read back; 7 of 7 mutants caught (function, routing, clock select, set/clear, I/O block mode, input inversion, CCC-GL). 6 Verilog designs through the front end: source RTL, packed netlist and configured device agree on 400 steps each |
| Physical (tile) | LibreLane 3.0.17, SKY130A `sky130_fd_sc_hd`: 145 x 155 µm, 1,294 std cells; Magic DRC 0, KLayout DRC 0, LVS 0, antenna 0; max slew 0 and max cap 0 in all 9 corners; setup +15.6 ns / hold +0.11 ns at a 20 ns configuration clock; one fanout warning (the clock-tree root drives 16 clock buffers, limit 10, no slew or cap violation) |
| Gate level | the routed tile netlist in the 8 x 6 core (JTAG load, unit-delay cell models): 7 of 7 sample tests pass |
| Timing model | delay classes measured on the routed tile at tt / ss / ff (`results/tile/arcs_*.txt`): segment pass 0.42 / 0.73 / 0.29 ns, segment end to new segment 1.71 / 3.33 / 1.07 ns, user flip-flop clock-to-output 2.39 / 4.75 / 1.52 ns |
| Top level (64 x 12) | see below |

Front-end results (`results/frontend/`, 64 x 12 device):

| design | tiles | LUTs | flip-flops | segments | fmax tt / ss / ff (MHz) | worst pad-to-pad tt (ns) |
|---|---|---|---|---|---|---|
| counter8 (enable, async reset) | 14 | 11 | 8 | 35 | 30.1 / 15.4 / 48.5 | 30.6 |
| lfsr16 (load, async set) | 18 | 18 | 16 | 66 | 38.3 / 19.8 / 61.2 | 18.0 |
| alu4 (combinational) | 59 | 59 | 0 | 191 | – | 59.8 |
| uart_tx (8N1) | 33 | 23 | 16 | 80 | 28.2 / 14.8 / 44.2 | 33.3 |
| seqdet (Moore FSM + counter) | 11 | 9 | 8 | 16 | 40.6 / 20.7 / 64.9 | 13.0 |
| pwm8 | 20 | 16 | 12 | 31 | 19.5 / 10.3 / 30.2 | 56.7 |

These speeds are those of a fabric built from standard cells: every routing switch is a synthesized multiplexer
(about 1.7 ns per segment hop at tt), where a commercial flash FPGA uses a pass transistor.

![tile layout](results/tile/layout.png)

See [docs/architecture.md](docs/architecture.md) for the tile, the configuration layout, the I/O block, the front end and what is deliberately not there (flash, PLL and RAM: the A3P030 has neither PLL nor RAM).

## Run it

```bash
python3 -m of130.gen_rtl 8 6 64 12      # rtl/of130_tile.v, rtl/of130_fabric_8x6.v, rtl/of130_fabric_64x12.v
python3 -m of130.make_tests             # place, route, bitstreams + expected vectors in build/tests/
tools/ci_sim.sh                         # needs iverilog, verilator and yosys
python3 -m of130.frontend designs/counter8.v counter8 --size 64x12 --out build/fe   # Verilog to bitstream
```

The physical flow runs in CI (`.github/workflows/ci.yml`): put `[flow:tile]` or `[flow:core]` in a commit message
or start the workflow by hand (`flow` input).

## Layout

```
of130/      architecture, RTL generator, router + bitstream writer, golden model, test designs
rtl/        generated Verilog
tb/         testbench: loads a bitstream through JTAG, reads it back, checks pad controls and vectors
designs/    Verilog designs for the front end
flow/tile/  LibreLane configuration of the logic tile (own SDC, delay-class script)
flow/core/  LibreLane configuration of the 64 x 12 core from 768 tile macros (written by gen_config.py)
results/    sign-off numbers and views written back by CI
docs/       architecture notes
```

## License

MIT, see [LICENSE](LICENSE).
