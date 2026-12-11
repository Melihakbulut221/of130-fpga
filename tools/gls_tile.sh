#!/bin/bash
# Gate-level check of the hardened tile: build the 8 x 6 fabric from the tile's final netlist
# (SKY130 cell models, unit delay) and run a sample of the 8 x 6 test bitstreams on it.
set -u
cd "$(dirname "$0")/.."
PDK=$(ls -d ~/pdk/ciel/sky130/versions/*/sky130A | head -1)
NL=flow/tile/runs/ci/final/nl/of130_tile.nl.v
[ -f "$NL" ] || { echo "no final netlist"; exit 1; }
python3 -m of130.gen_rtl 8 6 > /dev/null && python3 -m of130.make_tests > /dev/null || exit 1
mkdir -p build/gls
iverilog -g2012 -DGLS -DNO_READBACK -DFUNCTIONAL -DUNIT_DELAY=#1 -o build/gls/fabric_8x6.vvp \
    -DFABRIC=of130_fabric_8x6 -DNP=28 -DNBITS=4876 tb/tb_fabric.v rtl/of130_fabric_8x6.v "$NL" \
    $PDK/libs.ref/sky130_fd_sc_hd/verilog/primitives.v $PDK/libs.ref/sky130_fd_sc_hd/verilog/sky130_fd_sc_hd.v 2>&1 | grep -v -i warning | head -20
fail=0; total=0
while read -r name size np nb; do
    [ "$size" = "8x6" ] || continue
    case $name in counter4|adder4|seqmodes|lut_00|lut_42) ;; *) continue;; esac   # gate level is slow: a sample
    out=$(timeout 1200 vvp -n build/gls/fabric_8x6.vvp +bits=build/tests/$name.bits +vec=build/tests/$name.vec | grep -E "PASS|FAIL|step")
    total=$((total + 1)); echo "$name: $out" | head -4
    echo "$out" | grep -q "^PASS" || fail=$((fail + 1))
done < build/tests/manifest.txt
echo "== gate level: $((total - fail)) of $total tests pass"
