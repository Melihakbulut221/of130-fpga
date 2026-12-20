# Power grid of the OF130 chip (PDN_CFG of OpenROAD.GeneratePDN), taken over from the Ethernet MAC chip (same PDK and LibreLane 3.0.17): LibreLane's default grid
# (scripts/openroad/common/pdn_cfg.tcl: met1 rails, met4/met5 straps, met4/met5 core ring)
# plus what the default cannot do for sky130 pads:
#   * the core ring is strapped to the core-side met3 pins of the vccd / vssd pads
#     (-connect_to_pads restricted to met3 and to those two pad cells, so that the met4/met5
#     ring buses inside the pad cells are left alone),
#   * met3 is connected to both ring layers.
# Only vccd / vssd are part of the grid. The other ring buses (vddio, vssio, vdda, vssa,
# vddio_q, vssio_q) live in the pad cells and are joined by abutment (flow/chip_pad.tcl).
#
# pdngen only straps a pad whose core-side pins lie completely inside the span of the ring of
# their own net; a pad that is beyond a core corner (outside the core in x and in y) is
# skipped without a message. CORE_AREA is sized so that all eight vccd / vssd pads qualify.
#
# Where a met4 / met5 strap of the grid lies inside the width of a pad strap, pdngen extends
# it along the pad strap right into the pad cell (found in the Ethernet chip: a vssd met4 strap ran 40 um
# into the two vssd pads on the north and south side, over the met4 obstruction of the pad).
# PDN_OBSTRUCTIONS (flow/chip/chip_cfg.py) blocks met4 and met5 outside the core ring during pdngen.
#
# vccd and vssd have no top-level pin: the chip's pins are the bond pads, which the pad LEF
# does not tie to the VCCD / VSSD buses. The grid check that LibreLane runs after pdngen
# (check_power_grid, in scripts/openroad/pdn.tcl) would stop with PSM-0025 "does not contain
# any terminals" and the flow would count that as a power grid violation, so the check is run
# with -dont_require_terminals: it still reports every shape that is not connected to the
# rest of the net. IR drop is analysed from the pad straps (VSRC_LOC_FILES).
if { !$::env(PDN_ENABLE_PINS) && [info commands chip_check_power_grid] == "" } {
    rename check_power_grid chip_check_power_grid
    proc check_power_grid { args } {
        chip_check_power_grid {*}$args -dont_require_terminals
    }
}

source $::env(SCRIPTS_DIR)/openroad/common/set_global_connections.tcl
set_global_connections

# Guard for the silent skip described above: stop if a vccd / vssd pad is not inside the span
# of the core ring of its own net (power: inner ring, ground: outer ring).
proc chip_check_supply_pads {} {
    set block [ord::get_db_block]
    set dbu [$block getDefUnits]
    set core [$block getCoreArea]
    set inner [expr {int(($::env(PDN_CORE_RING_VOFFSET) + $::env(PDN_CORE_RING_VWIDTH)) * $dbu)}]
    set outer [expr {int($inner + ($::env(PDN_CORE_RING_VSPACING) + $::env(PDN_CORE_RING_VWIDTH)) * $dbu)}]
    set bad 0
    foreach inst [$block getInsts] {
        set master [[$inst getMaster] getName]
        if { $master == "sky130_ef_io__vccd_lvc_clamped_pad" } {
            set reach $inner
        } elseif { $master == "sky130_ef_io__vssd_lvc_clamped_pad" } {
            set reach $outer
        } else {
            continue
        }
        set box [$inst getBBox]
        set in_x [expr {[$box xMin] >= [$core xMin] - $reach && [$box xMax] <= [$core xMax] + $reach}]
        set in_y [expr {[$box yMin] >= [$core yMin] - $reach && [$box yMax] <= [$core yMax] + $reach}]
        if { !$in_x && !$in_y } {
            puts stderr "\[ERROR\] [$inst getName] ($master) is beyond a corner of the core ring: pdngen would not strap it. Move the pad or enlarge CORE_AREA."
            set bad 1
        }
    }
    if { $bad } { exit 1 }
}
chip_check_supply_pads

set_voltage_domain -name CORE -power $::env(VDD_NET) -ground $::env(GND_NET)

set arg_list [list]
if { $::env(PDN_ENABLE_PINS) } {
    lappend arg_list -pins "$::env(PDN_VERTICAL_LAYER) $::env(PDN_HORIZONTAL_LAYER)"
}
define_pdn_grid \
    -name stdcell_grid \
    -starts_with POWER \
    -voltage_domain CORE \
    {*}$arg_list

add_pdn_stripe \
    -grid stdcell_grid \
    -layer $::env(PDN_VERTICAL_LAYER) \
    -width $::env(PDN_VWIDTH) \
    -pitch $::env(PDN_VPITCH) \
    -offset $::env(PDN_VOFFSET) \
    -spacing $::env(PDN_VSPACING) \
    -starts_with POWER \
    -extend_to_core_ring

add_pdn_stripe \
    -grid stdcell_grid \
    -layer $::env(PDN_HORIZONTAL_LAYER) \
    -width $::env(PDN_HWIDTH) \
    -pitch $::env(PDN_HPITCH) \
    -offset $::env(PDN_HOFFSET) \
    -spacing $::env(PDN_HSPACING) \
    -starts_with POWER \
    -extend_to_core_ring

add_pdn_connect \
    -grid stdcell_grid \
    -layers "$::env(PDN_VERTICAL_LAYER) $::env(PDN_HORIZONTAL_LAYER)"

add_pdn_stripe \
    -grid stdcell_grid \
    -layer $::env(PDN_RAIL_LAYER) \
    -width $::env(PDN_RAIL_WIDTH) \
    -followpins

add_pdn_connect \
    -grid stdcell_grid \
    -layers "$::env(PDN_RAIL_LAYER) $::env(PDN_VERTICAL_LAYER)"

add_pdn_ring \
    -grid stdcell_grid \
    -layers "$::env(PDN_VERTICAL_LAYER) $::env(PDN_HORIZONTAL_LAYER)" \
    -widths "$::env(PDN_CORE_RING_VWIDTH) $::env(PDN_CORE_RING_HWIDTH)" \
    -spacings "$::env(PDN_CORE_RING_VSPACING) $::env(PDN_CORE_RING_HSPACING)" \
    -core_offset "$::env(PDN_CORE_RING_VOFFSET) $::env(PDN_CORE_RING_HOFFSET)" \
    -connect_to_pads \
    -connect_to_pad_layers met3 \
    -power_pads sky130_ef_io__vccd_lvc_clamped_pad \
    -ground_pads sky130_ef_io__vssd_lvc_clamped_pad

add_pdn_connect -grid stdcell_grid -layers "met3 $::env(PDN_VERTICAL_LAYER)"
add_pdn_connect -grid stdcell_grid -layers "met3 $::env(PDN_HORIZONTAL_LAYER)"

define_pdn_grid \
    -macro \
    -default \
    -name macro \
    -starts_with POWER \
    -halo "$::env(PDN_HORIZONTAL_HALO) $::env(PDN_VERTICAL_HALO)"

add_pdn_connect \
    -grid macro \
    -layers "$::env(PDN_VERTICAL_LAYER) $::env(PDN_HORIZONTAL_LAYER)"
