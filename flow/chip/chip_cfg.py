# Chip part of flow/core/gen_config.py (run there with OF130_CHIP set, in its namespace: cfg, W, H, F, DIE, CM, SH,
# inst, TW, TH, HERE, SUBST). Turns the core configuration into the padded chip's:
#   * rtl/of130_chip_WxH.v from of130/gen_chip.py, the core shifted by SH inside the pad ring
#   * pad.tcl: the pad ring, every I/O block pad opposite the middle of its tile, the other pads in between
#   * the power grid of the core plus a core ring strapped to the vccd / vssd pads (../chip/pdn.tcl)
# Pad rules from the Ethernet MAC chip (same PDK and LibreLane version): rows rotated R180, at least 10 um between two
# signal pads and 12 um next to a supply pad (DRC between the pads' edge structures), one connect slice per side for
# VCCHIB / VSWITCH, whole micrometres (1 um filler site).
from of130 import gen_chip as GC  # noqa: E402

GC.main([str(W), str(H)])
D = f"of130_chip_{W}x{H}"
DW, DH = round(DIE[2] + 2 * SH, 2), round(DIE[3] + 2 * SH, 2)
CA = [round(SH + CM, 2), round(SH + CM, 2), round(SH + DIE[2] - CM, 2), round(SH + DIE[3] - CM, 2)]
CORNER_W, CORNER_H, CONNECT = 200, 204, 20
WIDTH = {"io": 80, "jtag": 80, "gpad": 80, "supply": 75}
P = GC.pads(F)


def tile_mid(e, side):
    """Middle of the tile an I/O block pad serves, along its side."""
    if side in "SN":
        x, _ = inst[f"u_core.u_fabric.t_{e['ref']}_{0 if side == 'S' else H - 1}"]["location"]
        return x + TW / 2
    _, y = inst[f"u_core.u_fabric.t_{0 if side == 'W' else W - 1}_{e['ref']}"]["location"]
    return y + TH / 2


def place_side(side):
    """Pad positions (lower edge along the row, whole um) of one side: I/O pads at their tiles, the others spread
    evenly and merged in by position, then pushed apart to the minimum gaps."""
    lo = CORNER_W if side in "SN" else CORNER_H
    hi = (DW if side in "SN" else DH) - lo
    items = [dict(e, w=WIDTH[e["kind"]], want=tile_mid(e, side)) for e in P[side]["io"]]
    ex = P[side]["extra"]
    for j, e in enumerate(ex):
        items.append(dict(e, w=WIDTH[e["kind"]], want=lo + CONNECT + (j + 0.5) / len(ex) * (hi - lo - CONNECT)))
    items.sort(key=lambda e: e["want"])
    gap = lambda a, b: 12 if "supply" in (a["kind"], b["kind"]) else 10
    first = {"kind": "connect", "w": CONNECT}
    pos, prev, end = [], first, lo + CONNECT
    for e in items:
        p = max(round(e["want"] - e["w"] / 2), end + gap(prev, e))
        pos.append(p)
        prev, end = e, p + e["w"]
    if end > hi:                                   # push back from the far end
        nxt = hi
        for i in range(len(items) - 1, -1, -1):
            g = gap(items[i], items[i + 1]) if i + 1 < len(items) else 0
            pos[i] = min(pos[i], nxt - g - items[i]["w"])
            nxt = pos[i]
    end, prev = lo + CONNECT, first
    for e, p in zip(items, pos):
        assert p >= end + gap(prev, e), f"{side}: pads do not fit ({e['name']})"
        end, prev = p + e["w"], e
    assert end <= hi, f"{side}: pads do not fit"
    return lo, [(e, p) for e, p in zip(items, pos)]


ring = {s: place_side(s) for s in "SNWE"}
row = {"S": "IO_SOUTH", "N": "IO_NORTH", "W": "IO_WEST", "E": "IO_EAST"}
T = ["# Pad ring of %s, written by flow/chip/chip_cfg.py (PAD_CFG of OpenROAD.PadRing)." % D,
     "source $::env(SCRIPTS_DIR)/openroad/common/set_global_connections.tcl",
     "set_global_connections",
     "set block [ord::get_db_block]",
     "make_io_sites -horizontal_site $::env(PAD_SITE_NAME) -vertical_site $::env(PAD_SITE_NAME) \\",
     "    -corner_site $::env(PAD_CORNER_SITE_NAME) -offset $::env(PAD_EDGE_SPACING) \\",
     "    -rotation_horizontal R180 -rotation_vertical R180 -rotation_corner R180",
     "set connect sky130_ef_io__connect_vcchib_vccd_and_vswitch_vddio_slice_20um"]
for s in "SNWE":
    lo, pl = ring[s]
    T.append(f"place_pad -row {row[s]} -location {lo} -master $connect connect_{s.lower()}")
    T += [f"place_pad -row {row[s]} -location {p} {e['name']}" for e, p in pl]
T += ["place_corners {*}$::env(PAD_CORNER)",
      "foreach r { IO_NORTH IO_SOUTH IO_WEST IO_EAST } { place_io_fill -row $r {*}$::env(PAD_FILLERS) }",
      "connect_by_abutment",
      "# terminals on the bond pads; a supply pad's bond pad has a net (USE_POWER_PINS) but no terminal yet",
      "foreach inst [$block getInsts] {",
      "    set master_name [[$inst getMaster] getName]",
      "    foreach master_pin $::env(PAD_PLACE_IO_TERMINALS) {",
      "        lassign [split $master_pin /] want_master pin_name",
      "        if { $master_name != $want_master } { continue }",
      "        set iterm [$inst findITerm $pin_name]",
      "        if { $iterm == \"NULL\" } { continue }",
      "        set net [$iterm getNet]",
      "        if { $net == \"NULL\" } { puts \"\\[WARNING\\] [$inst getName]/$pin_name has no net\"; continue }",
      "        if { [llength [$net getBTerms]] == 0 } {",
      "            set bterm [odb::dbBTerm_create $net [$net getName]]",
      "            $bterm setSigType [$net getSigType]",
      "            $bterm setIoType INOUT",
      "        }",
      "        place_io_terminals [$inst getName]/$pin_name",
      "    }",
      "}",
      "remove_io_rows"]
open(os.path.join(HERE, "pad.tcl"), "w").write("\n".join(T) + "\n")

# IR drop sources: where the vccd / vssd pads meet the core ring (power ring inside, ground ring outside)
loc = {"vccd": [], "vssd": []}
for s in "SNWE":
    for e, p in ring[s][1]:
        if e["kind"] == "supply" and e["net"] in loc:
            d = 9 if e["net"] == "vccd" else 17
            c = p + e["w"] / 2
            x, y = {"S": (c, CA[1] - d), "N": (c, CA[3] + d), "W": (CA[0] - d, c), "E": (CA[2] + d, c)}[s]
            loc[e["net"]].append(f"{x:.2f},{y:.2f},6.0,1.8")
for n in loc:
    open(os.path.join(HERE, f"{n}.loc"), "w").write("\n".join(loc[n]) + "\n")

PDK = "pdk_dir::libs.ref/sky130_fd_io"
corners = {"*_tt_025C_1v80": ("tt_tt_025C_1v80_3v30", "tt_025C_1v80_3v30_3v30", "tt_025C_1v80_3v30"),
           "*_ss_100C_1v60": ("ss_ss_100C_1v60_3v00", "ss_100C_1v60_3v00_3v00", "ss_100C_1v60_3v00"),
           "*_ff_n40C_1v95": ("ff_ff_n40C_1v95_5v50", "ff_n40C_1v95_5v50_5v50", "ff_n40C_1v95_5v50")}
pad_libs = {k: [f"{PDK}/lib/sky130_ef_io__gpiov2_pad_wrapped_{g}.lib",
                f"{PDK}/lib/sky130_ef_io__vccd_lvc_clamped_pad_{c2}.lib",
                f"{PDK}/lib/sky130_ef_io__vssd_lvc_clamped_pad_{c1}.lib",
                f"{PDK}/lib/sky130_ef_io__vddio_hvc_clamped_pad_{c2}.lib",
                f"{PDK}/lib/sky130_ef_io__vssio_hvc_clamped_pad_{c2}.lib",
                f"{PDK}/lib/sky130_ef_io__vdda_hvc_clamped_pad_{c2}.lib",
                f"{PDK}/lib/sky130_ef_io__vssa_hvc_clamped_pad_{c2}.lib"] for k, (g, c2, c1) in corners.items()}
m = 30   # met4 / met5 kept out of the pad ring during pdngen (outer core ring edge is 20 um outside the core area)
cfg.update({
    "DESIGN_NAME": D,
    "VERILOG_FILES": [f"dir::../../rtl/{D}.v"] + cfg["VERILOG_FILES"],
    # TCK through two pads and an 11 mm clock tree: JTAG at up to 10 MHz on the padded chip
    "CLOCK_PERIOD": 100,
    "PNR_SDC_FILE": "dir::../chip/chip_pnr.sdc", "SIGNOFF_SDC_FILE": "dir::../chip/chip.sdc",
    "DIE_AREA": [0, 0, DW, DH], "CORE_AREA": CA,
    "VDD_NETS": ["vccd"], "GND_NETS": ["vssd"],
    "PDN_MACRO_CONNECTIONS": [".*t_.* vccd vssd VPWR VGND"],
    "PAD_CFG": "dir::pad.tcl",
    "PAD_SOUTH": [e["name"] for e, _ in ring["S"][1]], "PAD_NORTH": [e["name"] for e, _ in ring["N"][1]],
    "PAD_WEST": [e["name"] for e, _ in ring["W"][1]], "PAD_EAST": [e["name"] for e, _ in ring["E"][1]],
    "PAD_LEFS": [f"{PDK}/lef/sky130_ef_io.lef"],
    "PAD_GDS": [f"{PDK}/gds/sky130_fd_io.gds", f"{PDK}/gds/sky130_ef_io.gds",
                f"{PDK}/gds/sky130_ef_io__gpiov2_pad_wrapped.gds",
                f"{PDK}/gds/sky130_ef_io__connect_vcchib_vccd_and_vswitch_vddio_slice_20um.gds"],
    "PAD_VERILOG_MODELS": [f"{PDK}/verilog/sky130_ef_io.v"],
    "PAD_LIBS": pad_libs,
    "PAD_FAKE_SITES": {"sky130_io_site": [1, 197.965], "sky130_io_corner_site": [200, 204]},
    "PAD_SITE_NAME": "sky130_io_site", "PAD_CORNER_SITE_NAME": "sky130_io_corner_site",
    "PAD_CORNER": ["sky130_ef_io__corner_pad"],
    "PAD_FILLERS": ["sky130_ef_io__com_bus_slice_20um", "sky130_ef_io__com_bus_slice_10um",
                    "sky130_ef_io__com_bus_slice_5um", "sky130_ef_io__com_bus_slice_1um"],
    "PAD_EDGE_SPACING": 0,
    "PAD_PLACE_IO_TERMINALS": ["sky130_ef_io__gpiov2_pad_wrapped/PAD", "sky130_ef_io__vccd_lvc_clamped_pad/VCCD_PAD",
                               "sky130_ef_io__vssd_lvc_clamped_pad/VSSD_PAD", "sky130_ef_io__vddio_hvc_clamped_pad/VDDIO_PAD",
                               "sky130_ef_io__vssio_hvc_clamped_pad/VSSIO_PAD", "sky130_ef_io__vdda_hvc_clamped_pad/VDDA_PAD",
                               "sky130_ef_io__vssa_hvc_clamped_pad/VSSA_PAD"],
    "PDN_CORE_RING": True, "PDN_CORE_RING_CONNECT_TO_PADS": True,
    "PDN_CORE_RING_VWIDTH": 6, "PDN_CORE_RING_HWIDTH": 6, "PDN_CORE_RING_VSPACING": 2, "PDN_CORE_RING_HSPACING": 2,
    "PDN_CORE_RING_VOFFSET": 6, "PDN_CORE_RING_HOFFSET": 6,
    "PDN_ENABLE_PINS": False, "PDN_CFG": "dir::../chip/pdn.tcl",
    "PDN_OBSTRUCTIONS": [[l, 0, 0, DW, CA[1] - m] for l in ("met4", "met5")]
                        + [[l, 0, CA[3] + m, DW, DH] for l in ("met4", "met5")]
                        + [[l, 0, CA[1] - m, CA[0] - m, CA[3] + m] for l in ("met4", "met5")]
                        + [[l, CA[2] + m, CA[1] - m, DW, CA[3] + m] for l in ("met4", "met5")],
    "VSRC_LOC_FILES": {"vccd": "dir::vccd.loc", "vssd": "dir::vssd.loc"},
    # the bond-pad nets and the pads' 3.3 V tie nets stay as they are
    "RSZ_DONT_TOUCH_RX": r"^(\w+_hv[01]|tck|tms|tdi|trst_n|tdo|gpad\[\d+\]|io\[\d+\])$",
    "DESIGN_REPAIR_BUFFER_INPUT_PORTS": False, "DESIGN_REPAIR_BUFFER_OUTPUT_PORTS": False,
    "DESIGN_REPAIR_TIE_FANOUT": False, "DIODE_ON_PORTS": "none",
    "MAGIC_EXT_ABSTRACT_CELLS": ["of130_tile", "sky130_ef_io__.*", "sky130_fd_io__.*"],
    # Magic reads the pad cells as their abstract views: on the pads' GDS its sky130 deck reports 1.95 million markers,
    # all I/O-cell device rules (LV / MV diffusion spacing, HV n-well, poly.7), while KLayout's full deck finds 0 on
    # the same GDS. Tiles and standard cells stay real layout.
    "MAGIC_DRC_MAGLEFS": [f"{PDK}/maglef/sky130_ef_io__{c}.mag" for c in (
        "gpiov2_pad_wrapped", "vccd_lvc_clamped_pad", "vssd_lvc_clamped_pad", "vddio_hvc_clamped_pad",
        "vssio_hvc_clamped_pad", "vdda_hvc_clamped_pad", "vssa_hvc_clamped_pad", "corner_pad", "com_bus_slice_20um",
        "com_bus_slice_10um", "com_bus_slice_5um", "com_bus_slice_1um", "connect_vcchib_vccd_and_vswitch_vddio_slice_20um")],
    "ERROR_ON_ILLEGAL_OVERLAPS": False, "MAGIC_CAPTURE_ERRORS": False,
})
# the Chip flow has no Magic.WriteLEF and no Odb.CheckDesignAntennaProperties (no core LEF is written), and adds the
# seal ring, metal fill and density check in KLayout
cfg["meta"] = dict(cfg["meta"], flow="Chip", substituting_steps={
    k: v for k, v in SUBST.items() if k not in ("Magic.WriteLEF", "Odb.CheckDesignAntennaProperties")})
cfg.pop("IO_PIN_ORDER_CFG", None)
print("chip", D, "die", DW, "x", DH, "um", "core area", CA,
      "pads", {s: len(ring[s][1]) for s in "SNWE"})
