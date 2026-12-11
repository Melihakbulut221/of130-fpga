#!/bin/bash
# Netlist check of the hardened 64 x 12 core: its final gate-level netlist (JTAG, CCC-GL, I/O blocks, buffer and clock
# trees, every wire between the 768 tile macros) is turned into plain Verilog by yosys from the cell library's
# functions, the tiles stay RTL (their own gate level is checked in tools/gls_tile.sh), and Verilator loads
# bitstreams through JTAG into it: the A3P030-sized shift register and front-end designs.
set -u
cd "$(dirname "$0")/.."
PDK=$(ls -d ~/pdk/ciel/sky130/versions/*/sky130A | head -1)
D=of130_core_64x12
NLZ=results/core/macro/$D.nl.v.gz
[ -f $NLZ ] || { echo "no core netlist"; exit 1; }
mkdir -p build/gls
gunzip -c $NLZ > build/gls/$D.nl.v
yosys -q -l build/gls/yosys_gl.log -p "read_liberty -ignore_miss_func $PDK/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib;
    read_verilog -lib flow/core/tile_bb.v; read_verilog build/gls/$D.nl.v; hierarchy -top $D; flatten; opt_clean; stat;
    write_verilog -noattr build/gls/${D}_gl.v" || { tail -30 build/gls/yosys_gl.log; exit 1; }
grep -A30 "Number of cells" build/gls/yosys_gl.log | head -30
python3 -m of130.gen_rtl 64 12 > /dev/null && python3 -m of130.make_tests > /dev/null || exit 1
read -r _ _ NP NB < <(grep "^longshift " build/tests/manifest.txt)
verilator --binary --timing -O2 -Wno-fatal -Wno-lint -Wno-style -Wno-UNOPTFLAT -Wno-LATCH -Wno-COMBDLY -Wno-MULTIDRIVEN -DNO_READBACK \
    --top-module tb -DCORE=$D -DNP=$NP -DNBITS=$NB -Mdir build/gls/vl -o core tb/tb_core.v rtl/of130_tile.v build/gls/${D}_gl.v \
    > build/gls/vl.log 2>&1 || { tail -30 build/gls/vl.log; exit 1; }
fail=0; total=0
run() { out=$(build/gls/vl/core +bits=$1.bits +vec=$1.vec +ioc=$1.ioc 2>&1 | grep -E "PASS|FAIL|step" | head -4); total=$((total+1)); echo "$(basename $1): $out"; echo "$out" | grep -q "^PASS" || fail=$((fail+1)); }
run build/tests/longshift
python3 -m of130.mutate > /dev/null && { out=$(build/gls/vl/core +bits=build/tests/mut_longshift.bits +vec=build/tests/mut_longshift.vec +ioc=build/tests/mut_longshift.ioc | grep -E "PASS|FAIL"); echo "mutant mut_longshift (must fail): $out"; echo "$out" | grep -q "^FAIL" || fail=$((fail+1)); }
for t in counter8 uart_tx; do
    python3 -m of130.frontend designs/$t.v $t --size 64x12 --out build/gls/fe > /dev/null 2>&1 && run build/gls/fe/$t || { echo "$t: front end failed"; fail=$((fail+1)); }
done
echo "== core netlist: $((total - fail)) of $total pass"
