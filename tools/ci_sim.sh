#!/bin/bash
# Generate the RTL, place and route every test design, then load each bitstream through JTAG into the device RTL
# (of130_core_<W>x<H>) and check it. Verilator runs every test; Icarus re-runs a sample on the 8 x 6 device as a
# second, independent simulator. Then the mutation check and the Verilog front-end tests (tools/ci_frontend.sh).
set -u
cd "$(dirname "$0")/.."
python3 -m of130.gen_rtl 8 6 64 12 || exit 1
python3 -m of130.make_tests || exit 1
mkdir -p build/sim
verilator --lint-only -Wall -Wno-DECLFILENAME -Wno-UNUSEDSIGNAL -Wno-UNOPTFLAT rtl/of130_tile.v --top-module of130_tile > build/lint.log 2>&1
echo "verilator lint (tile): exit $?"; head -30 build/lint.log
: > build/sim/results.txt
fail=0; total=0
ICARUS_TESTS="lut_00 lut_21 counter4 adder4 seqmodes iomodes clkdiv"
vexe() {   # size np nb -> path of the Verilator binary of that device size (built once)
    local exe=build/sim/vl_$1/core
    if [ ! -f $exe ]; then
        verilator --binary --timing -O2 -Wno-fatal -Wno-lint -Wno-style -Wno-UNOPTFLAT -Wno-LATCH -Wno-COMBDLY \
            --top-module tb -DCORE=of130_core_$1 -DNP=$2 -DNBITS=$3 -Mdir build/sim/vl_$1 -o core \
            tb/tb_core.v rtl/of130_tile.v rtl/of130_fabric_$1.v rtl/of130_core_$1.v > build/sim/vl_$1.log 2>&1 \
            || { tail -30 build/sim/vl_$1.log >&2; echo "verilator compile $1 failed" >&2; exit 1; }
    fi
    echo $exe
}
check() {   # dir name label command...
    local dir=$1 name=$2 label=$3; shift 3
    local out
    out=$( { time -p "$@" +bits=$dir/$name.bits +vec=$dir/$name.vec +ioc=$dir/$name.ioc ; } 2>&1 | grep -E "PASS|FAIL|step|differ|IDCODE|^real" | tr '\n' ' ')
    total=$((total + 1))
    echo "$name [$label]: $out" | tee -a build/sim/results.txt
    echo "$out" | grep -q "PASS" || fail=$((fail + 1))
}
while read -r name size np nb; do
    exe=$(vexe $size $np $nb) || exit 1
    check build/tests $name verilator $exe
    if [ "$size" = "8x6" ] && echo " $ICARUS_TESTS " | grep -q " $name "; then
        vvp=build/sim/core_$size.vvp
        [ -f $vvp ] || iverilog -g2005 -o $vvp -DCORE=of130_core_$size -DNP=$np -DNBITS=$nb tb/tb_core.v rtl/of130_tile.v rtl/of130_fabric_$size.v rtl/of130_core_$size.v || { echo "icarus compile failed"; exit 1; }
        check build/tests $name icarus vvp -n $vvp
    fi
done < build/tests/manifest.txt
echo "== hand-placed designs: $((total - fail)) of $total runs pass"
# mutation check: one flipped configuration bit per mutant; every one must FAIL
python3 -m of130.mutate > /dev/null || exit 1
caught=0; nm=0
while read -r name size np nb what; do
    out=$($(vexe $size $np $nb) +bits=build/tests/$name.bits +vec=build/tests/$name.vec +ioc=build/tests/$name.ioc 2>&1 | grep -E "PASS|FAIL" | head -1)
    nm=$((nm + 1)); echo "$name ($what): $out" | tee -a build/sim/results.txt
    echo "$out" | grep -q "^FAIL" && caught=$((caught + 1))
done < build/tests/mutants.txt
echo "== mutants caught: $caught of $nm"
# Verilog designs through the front end (yosys -> pack -> place -> route -> bitstream), checked against the source RTL
ffail=0
if [ -x tools/ci_frontend.sh ]; then tools/ci_frontend.sh || ffail=1; fi
[ $fail -eq 0 ] && [ $caught -eq $nm ] && [ $ffail -eq 0 ]
