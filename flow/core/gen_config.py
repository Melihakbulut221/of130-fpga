"""Writes flow/core/config.json, pins.cfg and tile_bb.v: the A3P030-sized OF130 core (64 x 12 tiles) built from the
hardened logic tile (flow/tile, views in results/tile/macro) placed as 768 macros on a regular grid.

Between the tiles run channels with standard-cell rows: they carry the tile-to-tile wires (almost all between
neighbours, the pins of a tile face the neighbour they connect to), the global, hold and shift-enable buffer trees,
the TCK clock tree, and the logic around the array (JTAG, CCC-GL, 152 I/O blocks), which sits in the margin strips
next to the pins of its pads. The core pins are ordered along each edge like the pad positions they serve.

Lessons from earlier tiled top levels (AK130-1000X) are applied: signals stay off the tiles on met1-met4 except for
a thin band at the pin edges (ROUTING_OBSTRUCTIONS), top-level routing stops at met4, power reaches each tile through
the top's met5 straps crossing the tile's met4 straps, and long wires get repeaters.
"""
import json
import os
import re
import sys

SRC = os.path.dirname(os.path.abspath(__file__))
# OF130_CORE_DIR / OF130_CORE_SIZE: write the config of a smaller core into another flow directory (flow/core_mini
# builds an 8 x 6 core with the same recipe in about an hour, to look at sign-off reports before the 64 x 12 run)
HERE = os.path.abspath(os.environ.get("OF130_CORE_DIR", SRC))
sys.path.insert(0, os.path.join(SRC, "..", ".."))
from of130 import arch as A  # noqa: E402

import gzip
import shutil

MAC = os.path.join(SRC, "..", "..", "results", "tile", "macro")
if not os.path.exists(os.path.join(MAC, "of130_tile.gds")):           # stored compressed in the repository
    with gzip.open(os.path.join(MAC, "of130_tile.gds.gz")) as a, open(os.path.join(MAC, "of130_tile.gds"), "wb") as b:
        shutil.copyfileobj(a, b)



def strip_comb(src, dst):
    """Copy a tile liberty without its combinational arcs. Placed side by side, 768 tiles joined through those
    arcs form configurable combinational loops beyond counting, and OpenSTA ran out of 50 GB enumerating them.
    The configuration-clock arcs (cfg_in / cfg_sh setup and hold, cfg_out clock-to-output, clock tree) and every
    pin capacitance stay; user-path timing is of130/timing.py's job."""
    t = open(src).read()
    out, i, dropped = [], 0, 0
    while True:
        mt = re.compile(r"timing\s*\(\s*\)\s*\{").search(t, i)
        j = mt.start() if mt else -1
        if j < 0:
            out.append(t[i:])
            break
        k = t.index("{", j)
        depth, m = 1, k + 1
        while depth:
            depth += {"{": 1, "}": -1}.get(t[m], 0)
            m += 1
        if "timing_type : combinational" in t[j:m]:
            out.append(t[i:j])
            dropped += 1
        else:
            out.append(t[i:m])
        i = m
    open(dst, "w").write("".join(out))
    return dropped


LIBS = {}
for corner in ("tt_025C_1v80", "ss_100C_1v60", "ff_n40C_1v95"):
    dst = os.path.join(HERE, f"of130_tile__{corner}.noloop.lib")
    n = strip_comb(os.path.join(MAC, f"of130_tile__nom_{corner}.lib"), dst)
    LIBS[f"*_{corner}"] = [f"dir::of130_tile__{corner}.noloop.lib"]
print("combinational arcs dropped per corner:", n)

W, H = tuple(map(int, os.environ["OF130_CORE_SIZE"].split("x"))) if "OF130_CORE_SIZE" in os.environ else A.A3P030
F = A.Fabric(W, H)
# steps replaced by nothing. On the 64 x 12 core Magic DRC of the full GDS alone took 2 h 42 min and the run reached the
# 350 min CI job limit inside KLayout DRC, so CI runs both DRCs as separate jobs on the final GDS (OF130_KEEP_DRC=1
# writes the config those jobs use)
SUBST = {"Magic.WriteLEF": None, "Odb.CheckDesignAntennaProperties": None}
if (W, H) == tuple(A.A3P030) and not os.environ.get("OF130_KEEP_DRC"):
    SUBST.update({"Magic.DRC": None, "KLayout.DRC": None, "Checker.MagicDRC": None, "Checker.KLayoutDRC": None})
lef = open(os.path.join(MAC, "of130_tile.lef")).read()
TW, TH = map(float, re.search(r"SIZE\s+([\d.]+)\s+BY\s+([\d.]+)", lef).groups())
# channel widths: with 30 um the 64 x 12 core routed with 65 TritonRoute markers left and 7 slew violations (detours
# around congested channels after hold buffering); the 8 x 6 core was clean either way
CX, CY = 36.0, 36.0
MX, MY = 70.0, 70.0                 # margin strips (I/O block logic, pins)
PX, PY = TW + CX, TH + CY           # tile pitch
DIE = [0, 0, round(2 * MX + W * PX - CX, 2), round(2 * MY + H * PY - CY, 2)]
CM = 5.0                            # core margin
# first strap pair (VPWR at x, VGND at x + 3.3) in the left margin, then one in the middle of every vertical channel
VOFF = round(MX + TW + CX / 2 - 2.45 - PX - CM, 2)


# OF130_CHIP: the padded chip (of130/gen_chip.py). The core layout moves by SH into the ring of sky130_ef_io pads
# (pad 211 um deep, core power ring, room for the pad wires); SH is a whole number of 0.46 um sites.
CHIP = bool(os.environ.get("OF130_CHIP"))
SH = 294.4 if CHIP else 0.0
PFX = "u_core." if CHIP else ""


def snap(v, g=0.46):
    return round(round(v / g) * g, 2)


inst = {}
for y in range(H):
    for x in range(W):
        inst[f"{PFX}u_fabric.t_{x}_{y}"] = {"location": [snap(SH + MX + x * PX), snap(SH + MY + y * PY)], "orientation": "N"}

obs = []
for v in inst.values():
    x0, y0 = v["location"]
    x1, y1 = x0 + TW, y0 + TH
    obs += [["met1", x0, y0, x1, y1],
            ["met2", x0, y0 + 1, x1, y1 - 1],          # N/S pins are met2: keep a band at those edges
            ["met3", x0 + 1, y0 + 2, x1 - 1, y1 - 2],  # E/W pins are met3; 2 um above the met2 pins for via landings
            ["met4", x0, y0, x1, y1]]

cfg = {
    "DESIGN_NAME": f"of130_core_{W}x{H}",
    "VERILOG_FILES": [f"dir::../../rtl/of130_core_{W}x{H}.v", f"dir::../../rtl/of130_fabric_{W}x{H}.v"],
    "CLOCK_PORT": "tck", "CLOCK_PERIOD": 50,
    "PNR_SDC_FILE": "dir::../core/core_pnr.sdc", "SIGNOFF_SDC_FILE": "dir::../core/core.sdc",
    "FP_SIZING": "absolute", "DIE_AREA": DIE,
    "CORE_AREA": [CM, CM, DIE[2] - CM, DIE[3] - CM],
    "PL_TARGET_DENSITY_PCT": 45,
    # power: the tile's VPWR/VGND are met4 straps; met5 straps every 60 um cross each 155 um tile two or three times
    # and via down to them (macro grid). One met4 strap pair runs down the middle of every vertical channel (pitch =
    # tile pitch) and in both margins, feeding the cell rows of the channels.
    "PDN_VPITCH": PX, "PDN_VOFFSET": VOFF, "PDN_VWIDTH": 1.6, "PDN_VSPACING": 1.7,
    "PDN_HPITCH": 60, "PDN_HOFFSET": 20, "PDN_HWIDTH": 1.6, "PDN_HSPACING": 1.7,
    "PDN_HORIZONTAL_HALO": 3, "PDN_VERTICAL_HALO": 3,
    # cell rows in the channels: with the default 10 um macro halo the rows between two tiles were 10 um long, the
    # 13 um tap checkerboard left half of them without a well tap, and Magic (LU.2, LU.3, nwell.4) and LVS (floating
    # VPB of fill and decap cells) flagged every one; 3 um halos and taps every 6 um tap every row piece
    "FP_MACRO_HORIZONTAL_HALO": 3, "FP_MACRO_VERTICAL_HALO": 3, "FP_TAPCELL_DIST": 6,
    "STA_CORNERS": ["nom_tt_025C_1v80", "nom_ss_100C_1v60", "nom_ff_n40C_1v95"],
    "IO_PIN_ORDER_CFG": "dir::pins.cfg",
    "MACROS": {"of130_tile": {
        "gds": ["dir::../../results/tile/macro/of130_tile.gds"],
        "lef": ["dir::../../results/tile/macro/of130_tile.lef"],
        "lib": LIBS,
        "vh": ["dir::tile_bb.v"],
        "instances": inst}},
    "PDN_MACRO_CONNECTIONS": [".*t_.* VPWR VGND VPWR VGND"],
    "MAGIC_EXT_ABSTRACT_CELLS": ["of130_tile"],
    "RT_MAX_LAYER": "met4",
    "ROUTING_OBSTRUCTIONS": obs,
    "ERROR_ON_MAGIC_DRC": False, "ERROR_ON_KLAYOUT_DRC": False, "ERROR_ON_LVS_ERROR": False, "ERROR_ON_XOR_ERROR": False,
    # Magic DRC on the real GDS: on the DEF view the tile is its LEF abstract, whose big met3/met4 obstructions read as
    # wide metal (met3.3d) and whose cell abstracts carry n-wells without taps (nwell.4)
    "MAGIC_DRC_USE_GDS": True, "PRIMARY_GDSII_STREAMOUT_TOOL": "klayout",
    # no core LEF (it took 3 of the 5 hours of the first run): nothing places the core yet
    "meta": {"version": 2, "flow": "Classic", "substituting_steps": SUBST},
    "EXTRA_EXCLUDED_CELLS": ["sky130_fd_sc_hd__clkdlybuf4s*", "sky130_fd_sc_hd__dlygate4sd*", "sky130_fd_sc_hd__dlymetal6s*",
                             "sky130_fd_sc_hd__buf_1", "sky130_fd_sc_hd__clkbuf_1"],
    "RSZ_CORNERS": ["max_ss_100C_1v60", "min_ff_n40C_1v95"],
    "RUN_POST_GRT_DESIGN_REPAIR": True, "GRT_DESIGN_REPAIR_MAX_SLEW_PCT": 40, "GRT_DESIGN_REPAIR_MAX_CAP_PCT": 30,
    "DESIGN_REPAIR_MAX_WIRE_LENGTH": 500, "GRT_DESIGN_REPAIR_MAX_WIRE_LENGTH": 500,
    # clock tree: the first run had 25 TCK nets over 0.75 ns at ss (800 um wires) and leaf buffers with 11-13 sinks
    "CTS_CLK_MAX_WIRE_LENGTH": 350, "CTS_MAX_SLEW": 0.45, "CTS_SINK_CLUSTERING_SIZE": 8, "CTS_SINK_CLUSTERING_MAX_DIAMETER": 60,
    # the 64 x 12 run with 0.25 ns after global routing still ended 0.13 ns short at ff after detailed routing (4 paths)
    "PL_RESIZER_HOLD_SLACK_MARGIN": 0.5, "GRT_RESIZER_HOLD_SLACK_MARGIN": 0.5,
    "GRT_ANTENNA_REPAIR_ITERS": 10, "GRT_ANTENNA_REPAIR_MARGIN": 20, "DRT_ANTENNA_REPAIR_ITERS": 3,
    "DRT_OPT_ITERS": 40,
    # 64 x 12 with 3 um halos: global routing ended with 112 overflowing GCells (at most 2 tracks, met3/met4) and
    # stopped; detailed routing takes it from there, and route DRC, Magic, KLayout and LVS check the outcome
    "GRT_ALLOW_CONGESTION": True, "GRT_OVERFLOW_ITERS": 150,
    "LINTER_ERROR_ON_LATCH": False, "ERROR_ON_SYNTH_CHECKS": False,
    "DIODE_ON_PORTS": "in",
}
if CHIP:
    exec(open(os.path.join(SRC, "..", "chip", "chip_cfg.py")).read())
json.dump(cfg, open(os.path.join(HERE, "config.json"), "w"), indent=1)

# pins: every pad position's signals together, along the edge in the order of its tiles
SIG = ["pad_in", "pad_out", "pad_oe", "pad_pu", "pad_pd", "pad_slow", "pad_vtrip", "pad_inp_dis"]
esc = lambda s: s.replace("[", r"\[").replace("]", r"\]")
side = {"S": [], "N": [], "W": [], "E": []}
for p, (sd, k) in enumerate(F.pads):
    side[{"B": "S", "T": "N", "L": "W", "R": "E"}[sd]] += [esc(f"{s}[{p}]") for s in SIG]
side["W"] = ["tck", "tms", "tdi", "trst_n", "tdo"] + [esc(f"gpad[{g}]") for g in range(A.NG)] + side["W"]
with open(os.path.join(HERE, "pins.cfg") if not CHIP else os.devnull, "w") as f:
    for s in ("S", "N", "W", "E"):
        f.write(f"#{s}\n" + "\n".join(side[s]) + "\n")

# black box of the tile for lint and synthesis
src = open(os.path.join(SRC, "..", "..", "rtl", "of130_tile.v")).read()
ports = re.search(r"module of130_tile \((.*?)\);", src, re.S).group(1)
ports = re.sub(r"//[^\n]*", "", ports)
open(os.path.join(HERE, "tile_bb.v"), "w").write("// generated by flow/core/gen_config.py from rtl/of130_tile.v\n(* blackbox *)\nmodule of130_tile (\n`ifdef USE_POWER_PINS\n    inout VPWR,\n    inout VGND,\n`endif"
                                                  + ports.rstrip() + "\n);\nendmodule\n")
print("die", DIE, "mm2 %.2f" % (DIE[2] * DIE[3] * 1e-6), "tile", TW, TH, "tiles", len(inst), "obstructions", len(obs))
