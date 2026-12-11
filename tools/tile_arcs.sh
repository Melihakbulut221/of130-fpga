#!/bin/bash
# Measure the tile's pin-to-pin delay classes at three corners (after the tile flow): results/tile/arcs_<corner>.txt
set -u
cd "$(dirname "$0")/.."
PDK=$(ls -d ~/pdk/ciel/sky130/versions/*/sky130A | head -1)
R=flow/tile/runs/ci/final
python3 flow/tile/gen_arcs.py
if [ -f $R/nl/of130_tile.nl.v ]; then
    NL=$R/nl/of130_tile.nl.v; spef=$(ls $R/spef/nom*/of130_tile.nom*.spef 2>/dev/null | head -1)
    [ -n "$spef" ] || spef=$(ls $R/spef/*/*.spef | head -1)
else                                   # from the views kept in the repository
    M=results/tile/macro; mkdir -p build/arcs; NL=build/arcs/of130_tile.nl.v; spef=build/arcs/of130_tile.spef
    gunzip -c $M/of130_tile.nl.v.gz > $NL; gunzip -c $M/of130_tile.nom.spef.gz > $spef
fi
for c in tt_025C_1v80 ss_100C_1v60 ff_n40C_1v95; do
    docker run --rm -v "$PWD:/work" -v "$HOME/pdk:/pdk" -w /work \
        -e LIB=/pdk/${PDK#$HOME/pdk/}/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__$c.lib \
        -e NL=$NL -e SPEF=$spef -e OUT=results/tile/arcs_$c.txt \
        ghcr.io/librelane/librelane:3.0.17 sta -exit flow/tile/arcs.tcl 2>&1 | grep -v "^Warning\|STA-1140" | tail -5
    cat results/tile/arcs_$c.txt.root 2>/dev/null; rm -f results/tile/arcs_$c.txt.root
    python3 -m of130.timing --show results/tile/arcs_$c.txt | head -60
done
