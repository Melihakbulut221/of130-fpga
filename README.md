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

## Status (v0.1)

| | |
|---|---|
| Logic tile | 3-input cell (all 256 functions), D flip-flop, latch, enable D flip-flop, async set/clear from globals; 101 config bits |
| Routing | 8-neighbour local lines, segments of span 1/2/4 and 16 (E-W) / 12 (N-S) from every tile, 6 globals |
| Arrays | 8 x 6 (tests, 4,876-bit chain) and 64 x 12 = 768 tiles (A3P030-sized, 77,720-bit chain) |
| Configuration | shift chain of flip-flops with read-back (SKY130 has no flash switch in the open flow) |
| Verification | 47 test bitstreams, all passing in Verilator, 5 of them also in Icarus: every one of the 256 functions, a 4-bit counter, a 4-bit adder (all 256 input pairs), the sequential modes, a 7-stage shift register spread over the 768-tile array. Each load is read back through the chain. 5 mutants (one flipped config bit each: function, routing, clock select, set/clear, pad enable) are all caught |
| Physical (tile) | LibreLane 3.0.17, SKY130A `sky130_fd_sc_hd`: 146.2 x 156.9 µm, 1,316 std cells (101 config flip-flops), Magic DRC 0, KLayout DRC 0, LVS 0, antenna 0, setup slack +3.43 ns / hold +0.107 ns over all 9 corners at a 20 ns config clock |
| Gate level | the routed tile netlist placed 48 times as the 8 x 6 fabric (SKY130 cell models, unit delay) passes 5 of 5 sample tests |
| Open items | 22 max-slew pins on one net at the ss 100 °C corner (0.97 ns vs the flow's 0.75 ns limit; 0 at tt and ff); 64 x 12 array not hardened yet (at this tile size the core would be about 17.6 mm²: the flip-flop configuration costs far more area than a flash switch) |

![tile layout](results/tile/layout.png)

See [docs/architecture.md](docs/architecture.md) for the tile, the configuration layout and what is not done yet.

## Run it

```bash
python3 -m of130.gen_rtl 8 6 64 12      # rtl/of130_tile.v, rtl/of130_fabric_8x6.v, rtl/of130_fabric_64x12.v
python3 -m of130.make_tests             # place, route, bitstreams + expected vectors in build/tests/
tools/ci_sim.sh                         # needs iverilog and verilator
```

The physical flow runs in CI (`.github/workflows/ci.yml`): put `[flow:tile]` in a commit message or start the
workflow by hand.

## Layout

```
of130/      architecture, RTL generator, router + bitstream writer, golden model, test designs
rtl/        generated Verilog
tb/         testbench: loads a bitstream through the chain, reads it back, checks vectors
flow/tile/  LibreLane configuration of the logic tile
results/    sign-off numbers and views written back by CI
docs/       architecture notes
```

## License

MIT, see [LICENSE](LICENSE).
