# Pad ring of of130_chip_8x6, written by flow/chip/chip_cfg.py (PAD_CFG of OpenROAD.PadRing).
source $::env(SCRIPTS_DIR)/openroad/common/set_global_connections.tcl
set_global_connections
set block [ord::get_db_block]
make_io_sites -horizontal_site $::env(PAD_SITE_NAME) -vertical_site $::env(PAD_SITE_NAME) \
    -corner_site $::env(PAD_CORNER_SITE_NAME) -offset $::env(PAD_EDGE_SPACING) \
    -rotation_horizontal R180 -rotation_vertical R180 -rotation_corner R180
set connect sky130_ef_io__connect_vcchib_vccd_and_vswitch_vddio_slice_20um
place_pad -row IO_SOUTH -location 200 -master $connect connect_s
place_pad -row IO_SOUTH -location 397 p_io0
place_pad -row IO_SOUTH -location 489 p_vddio_s0
place_pad -row IO_SOUTH -location 578 p_io1
place_pad -row IO_SOUTH -location 759 p_io2
place_pad -row IO_SOUTH -location 940 p_io3
place_pad -row IO_SOUTH -location 1043 p_vssio_s1
place_pad -row IO_SOUTH -location 1130 p_io4
place_pad -row IO_SOUTH -location 1302 p_io5
place_pad -row IO_SOUTH -location 1483 p_io6
place_pad -row IO_SOUTH -location 1617 p_vssa_s2
place_pad -row IO_SOUTH -location 1704 p_io7
place_pad -row IO_NORTH -location 200 -master $connect connect_n
place_pad -row IO_NORTH -location 397 p_io8
place_pad -row IO_NORTH -location 489 p_vddio_n0
place_pad -row IO_NORTH -location 578 p_io9
place_pad -row IO_NORTH -location 759 p_io10
place_pad -row IO_NORTH -location 940 p_io11
place_pad -row IO_NORTH -location 1043 p_vssio_n1
place_pad -row IO_NORTH -location 1130 p_io12
place_pad -row IO_NORTH -location 1302 p_io13
place_pad -row IO_NORTH -location 1483 p_io14
place_pad -row IO_NORTH -location 1617 p_vdda_n2
place_pad -row IO_NORTH -location 1704 p_io15
place_pad -row IO_WEST -location 204 -master $connect connect_w
place_pad -row IO_WEST -location 285 p_tck
place_pad -row IO_WEST -location 402 p_io16
place_pad -row IO_WEST -location 492 p_tms
place_pad -row IO_WEST -location 593 p_io17
place_pad -row IO_WEST -location 690 p_vccd_w0
place_pad -row IO_WEST -location 784 p_io18
place_pad -row IO_WEST -location 892 p_vssd_w1
place_pad -row IO_WEST -location 979 p_io19
place_pad -row IO_WEST -location 1091 p_tdi
place_pad -row IO_WEST -location 1181 p_io20
place_pad -row IO_WEST -location 1292 p_trstn
place_pad -row IO_WEST -location 1382 p_io21
place_pad -row IO_WEST -location 1494 p_tdo
place_pad -row IO_EAST -location 204 -master $connect connect_e
place_pad -row IO_EAST -location 272 p_gpad0
place_pad -row IO_EAST -location 402 p_io22
place_pad -row IO_EAST -location 492 p_gpad1
place_pad -row IO_EAST -location 593 p_io23
place_pad -row IO_EAST -location 683 p_gpad2
place_pad -row IO_EAST -location 784 p_io24
place_pad -row IO_EAST -location 876 p_vddio_e0
place_pad -row IO_EAST -location 975 p_io25
place_pad -row IO_EAST -location 1067 p_vssio_e1
place_pad -row IO_EAST -location 1154 p_gpad3
place_pad -row IO_EAST -location 1244 p_io26
place_pad -row IO_EAST -location 1334 p_gpad4
place_pad -row IO_EAST -location 1424 p_io27
place_pad -row IO_EAST -location 1514 p_gpad5
place_corners {*}$::env(PAD_CORNER)
foreach r { IO_NORTH IO_SOUTH IO_WEST IO_EAST } { place_io_fill -row $r {*}$::env(PAD_FILLERS) }
connect_by_abutment
# terminals on the bond pads; a supply pad's bond pad has a net (USE_POWER_PINS) but no terminal yet
foreach inst [$block getInsts] {
    set master_name [[$inst getMaster] getName]
    foreach master_pin $::env(PAD_PLACE_IO_TERMINALS) {
        lassign [split $master_pin /] want_master pin_name
        if { $master_name != $want_master } { continue }
        set iterm [$inst findITerm $pin_name]
        if { $iterm == "NULL" } { continue }
        set net [$iterm getNet]
        if { $net == "NULL" } { puts "\[WARNING\] [$inst getName]/$pin_name has no net"; continue }
        if { [llength [$net getBTerms]] == 0 } {
            set bterm [odb::dbBTerm_create $net [$net getName]]
            $bterm setSigType [$net getSigType]
            $bterm setIoType INOUT
        }
        place_io_terminals [$inst getName]/$pin_name
    }
}
remove_io_rows
