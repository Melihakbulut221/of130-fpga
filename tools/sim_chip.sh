#!/bin/bash
# The padded 8 x 6 chip (rtl/of130_chip_8x6.v) with the SkyWater pad models of the PDK in Icarus: every 8 x 6 test
# bitstream goes in through the JTAG pads, the vectors are checked at the I/O pins, the pad cells' controls against the
# I/O block settings, and floating pins against their pull-up / pull-down / keeper (tb/tb_chip.v). Needs the PDK
# (~/pdk, as in CI) and iverilog.
set -u
cd "$(dirname "$0")/.."
PDK=$(ls -d ~/pdk/ciel/sky130/versions/*/sky130A | head -1)
V=$PDK/libs.ref/sky130_fd_io/verilog
S=8x6
python3 -m of130.gen_rtl 8 6 64 12 > /dev/null && python3 -m of130.gen_chip 8 6 > /dev/null || exit 1
[ -f build/tests/manifest.txt ] || python3 -m of130.make_tests > /dev/null || exit 1
mkdir -p build/chip
read -r _ _ NP NB < <(grep " $S " build/tests/manifest.txt | head -1)
iverilog -g2012 -DUSE_POWER_PINS -DFUNCTIONAL -DUNIT_DELAY=#1 -I $V -o build/chip/sim_$S \
    -DCHIP=of130_chip_$S -DNP=$NP -DNBITS=$NB -DPROBE="\"build/chip_probe_$S.vh\"" -DSUPPLY_PORTS="\"build/chip_supply_ports_$S.vh\"" \
    tb/tb_chip.v tb/sim_cells.v rtl/of130_chip_$S.v rtl/of130_core_$S.v rtl/of130_fabric_$S.v rtl/of130_tile.v \
    $V/sky130_ef_io.v $V/sky130_fd_io.v 2>&1 | grep -v -i "warning\|sorry: constant selects" | head -20
[ -f build/chip/sim_$S ] || { echo "chip compile failed"; exit 1; }
fail=0; total=0
while read -r name size np nb; do
    [ "$size" = "$S" ] || continue
    out=$(vvp -n build/chip/sim_$S +bits=build/tests/$name.bits +vec=build/tests/$name.vec +ioc=build/tests/$name.ioc 2>&1 \
          | grep -E "PASS|FAIL|step|pad |floating|IDCODE" | head -6 | tr '\n' ' ')
    total=$((total + 1)); echo "$name: $out"
    echo "$out" | grep -q "PASS" || fail=$((fail + 1))
done < build/tests/manifest.txt
echo "== chip $S with pad models: $((total - fail)) of $total pass"
[ $fail -eq 0 ]
