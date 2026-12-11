#!/bin/bash
# Verilog designs through the front end on the A3P030-sized device, then into the device RTL through JTAG.
# Three models must agree: the source RTL (iverilog), the packed netlist (of130/golden.py) and the device.
set -u
cd "$(dirname "$0")/.."
OUT=build/fe; mkdir -p $OUT; : > $OUT/manifest.txt
fail=0
for d in counter8:counter8 lfsr16:lfsr16 alu4:alu4 uart_tx:uart_tx seqdet:seqdet pwm8:pwm8; do
    f=${d%%:*}; top=${d#*:}
    if python3 -m of130.frontend designs/$f.v $top --size 64x12 --out $OUT --manifest $OUT/manifest.txt > $OUT/$top.log 2>&1; then
        python3 -c "import json;r=json.load(open('$OUT/${top}_report.json'));s=r['synthesis'];t=r.get('timing_ss_100C_1v60',{});print('$top', 'tiles',s['tiles'],'luts',s['luts'],'ffs',s['ffs'],'packed',s['packed'],'segments',r['route']['segments'],'route iters',r['route']['attempts'],'rtl/netlist mismatches',r['rtl_vs_netlist_mismatches'],'ss period ns',t.get('period_ns'),'comb ns',t.get('worst_comb_ns'))"
    else
        echo "$top: front end FAILED"; tail -20 $OUT/$top.log; fail=$((fail + 1))
    fi
done
# device: one Verilator binary of the 64 x 12 core without read-back (the hand-placed tests read back already)
[ -s $OUT/manifest.txt ] || { echo "== front end: $fail failures, no design reached the device"; exit 1; }
read -r _ size np nb < <(head -1 $OUT/manifest.txt)
exe=build/sim/vl_fe/core
verilator --binary --timing -O2 -Wno-fatal -Wno-lint -Wno-style -Wno-UNOPTFLAT -Wno-LATCH -Wno-COMBDLY -DNO_READBACK \
    --top-module tb -DCORE=of130_core_$size -DNP=$np -DNBITS=$nb -Mdir build/sim/vl_fe -o core \
    tb/tb_core.v rtl/of130_tile.v rtl/of130_fabric_$size.v rtl/of130_core_$size.v > build/sim/vl_fe.log 2>&1 || { tail -20 build/sim/vl_fe.log; exit 1; }
cut -d' ' -f1 $OUT/manifest.txt | xargs -P 4 -I{} sh -c "$exe +bits=$OUT/{}.bits +vec=$OUT/{}.vec +ioc=$OUT/{}.ioc 2>&1 | grep -E 'PASS|FAIL|step' | sed 's/^/{} [device]: /' > $OUT/{}.dev"
for t in $(cut -d' ' -f1 $OUT/manifest.txt); do
    cat $OUT/$t.dev | tee -a build/sim/results.txt
    grep -q PASS $OUT/$t.dev || fail=$((fail + 1))
done
echo "== front end: $fail failures"
[ $fail -eq 0 ]
