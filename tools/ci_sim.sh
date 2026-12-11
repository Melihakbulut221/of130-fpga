#!/bin/bash
# Generate the RTL, place and route every test design, then simulate each bitstream on the fabric RTL.
set -u
cd "$(dirname "$0")/.."
python3 -m of130.gen_rtl 8 6 64 12 || exit 1
python3 -m of130.make_tests || exit 1
verilator --lint-only -Wall -Wno-DECLFILENAME -Wno-UNUSEDSIGNAL -Wno-UNOPTFLAT rtl/of130_tile.v --top-module of130_tile > build/lint.log 2>&1
echo "verilator lint (tile): exit $?"; cat build/lint.log | head -30
fail=0; total=0
mkdir -p build/sim
while read -r name size np nb; do
    # small arrays: Icarus; the 768-tile array: Verilator (Icarus needs hours to shift 77,720 bits through it)
    if [ "$size" = "8x6" ]; then
        exe=build/sim/fabric_$size.vvp
        [ -f $exe ] || iverilog -g2005 -o $exe -DFABRIC=of130_fabric_$size -DNP=$np -DNBITS=$nb tb/tb_fabric.v rtl/of130_tile.v rtl/of130_fabric_$size.v || { echo "compile $size failed"; exit 1; }
        run="vvp -n $exe"
    else
        exe=build/sim/vl_$size/fabric
        [ -f $exe ] || verilator --binary --timing -O2 -Wno-fatal -Wno-lint -Wno-style -Wno-UNOPTFLAT -Wno-LATCH -Wno-COMBDLY \
            --top-module tb -DFABRIC=of130_fabric_$size -DNP=$np -DNBITS=$nb -Mdir build/sim/vl_$size -o fabric \
            tb/tb_fabric.v rtl/of130_tile.v rtl/of130_fabric_$size.v > build/sim/vl_$size.log 2>&1 || { tail -30 build/sim/vl_$size.log; echo "compile $size failed"; exit 1; }
        run="$exe"
    fi
    out=$( { time -p $run +bits=build/tests/$name.bits +vec=build/tests/$name.vec ; } 2>&1 | grep -E "PASS|FAIL|step|^real")
    total=$((total + 1))
    echo "$name $size: $out" | tee -a build/sim/results.txt | head -6
    echo "$out" | grep -q "PASS" || fail=$((fail + 1))
done < build/tests/manifest.txt
echo "== $((total - fail)) of $total tests pass"
[ $fail -eq 0 ]
