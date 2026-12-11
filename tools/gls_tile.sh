#!/bin/bash
# Gate-level check of the hardened tile: build the 8 x 6 device from the tile's final netlist (SKY130 cell models,
# unit delay; the core logic around it stays RTL), load a sample of the test bitstreams through JTAG and check them.
set -u
cd "$(dirname "$0")/.."
PDK=$(ls -d ~/pdk/ciel/sky130/versions/*/sky130A | head -1)
NL=flow/tile/runs/ci/final/nl/of130_tile.nl.v
[ -f "$NL" ] || { echo "no final netlist"; exit 1; }
python3 -m of130.gen_rtl 8 6 > /dev/null && python3 -m of130.make_tests > /dev/null || exit 1
mkdir -p build/gls
read -r _ _ NP NB < <(grep "^counter4 " build/tests/manifest.txt)
iverilog -g2012 -DGLS -DNO_READBACK -DFUNCTIONAL -DUNIT_DELAY=#1 -o build/gls/core_8x6.vvp \
    -DCORE=of130_core_8x6 -DNP=$NP -DNBITS=$NB tb/tb_core.v rtl/of130_core_8x6.v rtl/of130_fabric_8x6.v "$NL" \
    $PDK/libs.ref/sky130_fd_sc_hd/verilog/primitives.v $PDK/libs.ref/sky130_fd_sc_hd/verilog/sky130_fd_sc_hd.v 2>&1 | grep -v -i warning | head -20
fail=0; total=0
for name in lut_00 lut_42 counter4 adder4 seqmodes iomodes clkdiv; do
    out=$(timeout 1500 vvp -n build/gls/core_8x6.vvp +bits=build/tests/$name.bits +vec=build/tests/$name.vec +ioc=build/tests/$name.ioc | grep -E "PASS|FAIL|step")
    total=$((total + 1)); echo "$name: $out" | head -4
    echo "$out" | grep -q "^PASS" || fail=$((fail + 1))
done
echo "== gate level: $((total - fail)) of $total tests pass"
