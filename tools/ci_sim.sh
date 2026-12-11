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
: > build/sim/results.txt
# Verilator runs every test; Icarus re-runs a few on the 8 x 6 array as a second, independent simulator.
ICARUS_TESTS="lut_00 lut_21 counter4 adder4 seqmodes"
check() {   # name label command...
    local name=$1 label=$2; shift 2
    local out
    out=$( { time -p "$@" +bits=build/tests/$name.bits +vec=build/tests/$name.vec ; } 2>&1 | grep -E "PASS|FAIL|step|^real" | tr '\n' ' ')
    total=$((total + 1))
    echo "$name [$label]: $out" | tee -a build/sim/results.txt
    echo "$out" | grep -q "PASS" || fail=$((fail + 1))
}
while read -r name size np nb; do
    exe=build/sim/vl_$size/fabric
    if [ ! -f $exe ]; then
        verilator --binary --timing -O2 -Wno-fatal -Wno-lint -Wno-style -Wno-UNOPTFLAT -Wno-LATCH -Wno-COMBDLY \
            --top-module tb -DFABRIC=of130_fabric_$size -DNP=$np -DNBITS=$nb -Mdir build/sim/vl_$size -o fabric \
            tb/tb_fabric.v rtl/of130_tile.v rtl/of130_fabric_$size.v > build/sim/vl_$size.log 2>&1 || { tail -30 build/sim/vl_$size.log; echo "verilator compile $size failed"; exit 1; }
    fi
    check $name verilator $exe
    if [ "$size" = "8x6" ] && echo " $ICARUS_TESTS " | grep -q " $name "; then
        vvp=build/sim/fabric_$size.vvp
        [ -f $vvp ] || iverilog -g2005 -o $vvp -DFABRIC=of130_fabric_$size -DNP=$np -DNBITS=$nb tb/tb_fabric.v rtl/of130_tile.v rtl/of130_fabric_$size.v || { echo "icarus compile failed"; exit 1; }
        check $name icarus vvp -n $vvp
    fi
done < build/tests/manifest.txt
echo "== $((total - fail)) of $total runs pass"
# mutation check: one flipped configuration bit per mutant; every one must FAIL
python3 -m of130.mutate > /dev/null || exit 1
caught=0; nm=0
while read -r name size np nb what; do
    out=$(build/sim/vl_$size/fabric +bits=build/tests/$name.bits +vec=build/tests/$name.vec 2>&1 | grep -E "PASS|FAIL" | head -1)
    nm=$((nm + 1)); echo "$name ($what): $out" | tee -a build/sim/results.txt
    echo "$out" | grep -q "^FAIL" && caught=$((caught + 1))
done < build/tests/mutants.txt
echo "== mutants caught: $caught of $nm"
[ $fail -eq 0 ] && [ $caught -eq $nm ]
