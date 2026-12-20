# Pad ring of of130_chip_64x12, written by flow/chip/chip_cfg.py (PAD_CFG of OpenROAD.PadRing).
source $::env(SCRIPTS_DIR)/openroad/common/set_global_connections.tcl
set_global_connections
set block [ord::get_db_block]
make_io_sites -horizontal_site $::env(PAD_SITE_NAME) -vertical_site $::env(PAD_SITE_NAME) \
    -corner_site $::env(PAD_CORNER_SITE_NAME) -offset $::env(PAD_EDGE_SPACING) \
    -rotation_horizontal R180 -rotation_vertical R180 -rotation_corner R180
set connect sky130_ef_io__connect_vcchib_vccd_and_vswitch_vddio_slice_20um
place_pad -row IO_SOUTH -location 200 -master $connect connect_s
place_pad -row IO_SOUTH -location 397 p_io0
place_pad -row IO_SOUTH -location 578 p_io1
place_pad -row IO_SOUTH -location 670 p_vddio_s0
place_pad -row IO_SOUTH -location 759 p_io2
place_pad -row IO_SOUTH -location 940 p_io3
place_pad -row IO_SOUTH -location 1121 p_io4
place_pad -row IO_SOUTH -location 1302 p_io5
place_pad -row IO_SOUTH -location 1483 p_io6
place_pad -row IO_SOUTH -location 1575 p_vssio_s1
place_pad -row IO_SOUTH -location 1664 p_io7
place_pad -row IO_SOUTH -location 1845 p_io8
place_pad -row IO_SOUTH -location 2026 p_io9
place_pad -row IO_SOUTH -location 2207 p_io10
place_pad -row IO_SOUTH -location 2388 p_io11
place_pad -row IO_SOUTH -location 2480 p_vccd_s2
place_pad -row IO_SOUTH -location 2569 p_io12
place_pad -row IO_SOUTH -location 2750 p_io13
place_pad -row IO_SOUTH -location 2931 p_io14
place_pad -row IO_SOUTH -location 3112 p_io15
place_pad -row IO_SOUTH -location 3293 p_io16
place_pad -row IO_SOUTH -location 3385 p_vssd_s3
place_pad -row IO_SOUTH -location 3474 p_io17
place_pad -row IO_SOUTH -location 3655 p_io18
place_pad -row IO_SOUTH -location 3836 p_io19
place_pad -row IO_SOUTH -location 4017 p_io20
place_pad -row IO_SOUTH -location 4198 p_io21
place_pad -row IO_SOUTH -location 4290 p_vddio_s4
place_pad -row IO_SOUTH -location 4379 p_io22
place_pad -row IO_SOUTH -location 4560 p_io23
place_pad -row IO_SOUTH -location 4741 p_io24
place_pad -row IO_SOUTH -location 4922 p_io25
place_pad -row IO_SOUTH -location 5103 p_io26
place_pad -row IO_SOUTH -location 5199 p_vssio_s5
place_pad -row IO_SOUTH -location 5286 p_io27
place_pad -row IO_SOUTH -location 5465 p_io28
place_pad -row IO_SOUTH -location 5646 p_io29
place_pad -row IO_SOUTH -location 5827 p_io30
place_pad -row IO_SOUTH -location 6008 p_io31
place_pad -row IO_SOUTH -location 6111 p_vccd_s6
place_pad -row IO_SOUTH -location 6198 p_io32
place_pad -row IO_SOUTH -location 6370 p_io33
place_pad -row IO_SOUTH -location 6551 p_io34
place_pad -row IO_SOUTH -location 6732 p_io35
place_pad -row IO_SOUTH -location 6913 p_io36
place_pad -row IO_SOUTH -location 7023 p_vssd_s7
place_pad -row IO_SOUTH -location 7110 p_io37
place_pad -row IO_SOUTH -location 7275 p_io38
place_pad -row IO_SOUTH -location 7456 p_io39
place_pad -row IO_SOUTH -location 7637 p_io40
place_pad -row IO_SOUTH -location 7818 p_io41
place_pad -row IO_SOUTH -location 7935 p_vddio_s8
place_pad -row IO_SOUTH -location 8022 p_io42
place_pad -row IO_SOUTH -location 8180 p_io43
place_pad -row IO_SOUTH -location 8361 p_io44
place_pad -row IO_SOUTH -location 8542 p_io45
place_pad -row IO_SOUTH -location 8723 p_io46
place_pad -row IO_SOUTH -location 8847 p_vssio_s9
place_pad -row IO_SOUTH -location 8934 p_io47
place_pad -row IO_SOUTH -location 9085 p_io48
place_pad -row IO_SOUTH -location 9266 p_io49
place_pad -row IO_SOUTH -location 9447 p_io50
place_pad -row IO_SOUTH -location 9628 p_io51
place_pad -row IO_SOUTH -location 9759 p_vddio_s10
place_pad -row IO_SOUTH -location 9846 p_io52
place_pad -row IO_SOUTH -location 9990 p_io53
place_pad -row IO_SOUTH -location 10171 p_io54
place_pad -row IO_SOUTH -location 10352 p_io55
place_pad -row IO_SOUTH -location 10533 p_io56
place_pad -row IO_SOUTH -location 10671 p_vssio_s11
place_pad -row IO_SOUTH -location 10758 p_io57
place_pad -row IO_SOUTH -location 10895 p_io58
place_pad -row IO_SOUTH -location 11076 p_io59
place_pad -row IO_SOUTH -location 11257 p_io60
place_pad -row IO_SOUTH -location 11438 p_io61
place_pad -row IO_SOUTH -location 11583 p_vssa_s12
place_pad -row IO_SOUTH -location 11670 p_io62
place_pad -row IO_SOUTH -location 11800 p_io63
place_pad -row IO_NORTH -location 200 -master $connect connect_n
place_pad -row IO_NORTH -location 397 p_io64
place_pad -row IO_NORTH -location 578 p_io65
place_pad -row IO_NORTH -location 670 p_vddio_n0
place_pad -row IO_NORTH -location 759 p_io66
place_pad -row IO_NORTH -location 940 p_io67
place_pad -row IO_NORTH -location 1121 p_io68
place_pad -row IO_NORTH -location 1302 p_io69
place_pad -row IO_NORTH -location 1483 p_io70
place_pad -row IO_NORTH -location 1575 p_vssio_n1
place_pad -row IO_NORTH -location 1664 p_io71
place_pad -row IO_NORTH -location 1845 p_io72
place_pad -row IO_NORTH -location 2026 p_io73
place_pad -row IO_NORTH -location 2207 p_io74
place_pad -row IO_NORTH -location 2388 p_io75
place_pad -row IO_NORTH -location 2480 p_vccd_n2
place_pad -row IO_NORTH -location 2569 p_io76
place_pad -row IO_NORTH -location 2750 p_io77
place_pad -row IO_NORTH -location 2931 p_io78
place_pad -row IO_NORTH -location 3112 p_io79
place_pad -row IO_NORTH -location 3293 p_io80
place_pad -row IO_NORTH -location 3385 p_vssd_n3
place_pad -row IO_NORTH -location 3474 p_io81
place_pad -row IO_NORTH -location 3655 p_io82
place_pad -row IO_NORTH -location 3836 p_io83
place_pad -row IO_NORTH -location 4017 p_io84
place_pad -row IO_NORTH -location 4198 p_io85
place_pad -row IO_NORTH -location 4290 p_vddio_n4
place_pad -row IO_NORTH -location 4379 p_io86
place_pad -row IO_NORTH -location 4560 p_io87
place_pad -row IO_NORTH -location 4741 p_io88
place_pad -row IO_NORTH -location 4922 p_io89
place_pad -row IO_NORTH -location 5103 p_io90
place_pad -row IO_NORTH -location 5199 p_vssio_n5
place_pad -row IO_NORTH -location 5286 p_io91
place_pad -row IO_NORTH -location 5465 p_io92
place_pad -row IO_NORTH -location 5646 p_io93
place_pad -row IO_NORTH -location 5827 p_io94
place_pad -row IO_NORTH -location 6008 p_io95
place_pad -row IO_NORTH -location 6111 p_vccd_n6
place_pad -row IO_NORTH -location 6198 p_io96
place_pad -row IO_NORTH -location 6370 p_io97
place_pad -row IO_NORTH -location 6551 p_io98
place_pad -row IO_NORTH -location 6732 p_io99
place_pad -row IO_NORTH -location 6913 p_io100
place_pad -row IO_NORTH -location 7023 p_vssd_n7
place_pad -row IO_NORTH -location 7110 p_io101
place_pad -row IO_NORTH -location 7275 p_io102
place_pad -row IO_NORTH -location 7456 p_io103
place_pad -row IO_NORTH -location 7637 p_io104
place_pad -row IO_NORTH -location 7818 p_io105
place_pad -row IO_NORTH -location 7935 p_vddio_n8
place_pad -row IO_NORTH -location 8022 p_io106
place_pad -row IO_NORTH -location 8180 p_io107
place_pad -row IO_NORTH -location 8361 p_io108
place_pad -row IO_NORTH -location 8542 p_io109
place_pad -row IO_NORTH -location 8723 p_io110
place_pad -row IO_NORTH -location 8847 p_vssio_n9
place_pad -row IO_NORTH -location 8934 p_io111
place_pad -row IO_NORTH -location 9085 p_io112
place_pad -row IO_NORTH -location 9266 p_io113
place_pad -row IO_NORTH -location 9447 p_io114
place_pad -row IO_NORTH -location 9628 p_io115
place_pad -row IO_NORTH -location 9759 p_vddio_n10
place_pad -row IO_NORTH -location 9846 p_io116
place_pad -row IO_NORTH -location 9990 p_io117
place_pad -row IO_NORTH -location 10171 p_io118
place_pad -row IO_NORTH -location 10352 p_io119
place_pad -row IO_NORTH -location 10533 p_io120
place_pad -row IO_NORTH -location 10671 p_vssio_n11
place_pad -row IO_NORTH -location 10758 p_io121
place_pad -row IO_NORTH -location 10895 p_io122
place_pad -row IO_NORTH -location 11076 p_io123
place_pad -row IO_NORTH -location 11257 p_io124
place_pad -row IO_NORTH -location 11438 p_io125
place_pad -row IO_NORTH -location 11583 p_vdda_n12
place_pad -row IO_NORTH -location 11670 p_io126
place_pad -row IO_NORTH -location 11800 p_io127
place_pad -row IO_WEST -location 204 -master $connect connect_w
place_pad -row IO_WEST -location 367 p_tck
place_pad -row IO_WEST -location 457 p_io128
place_pad -row IO_WEST -location 593 p_io129
place_pad -row IO_WEST -location 732 p_tms
place_pad -row IO_WEST -location 822 p_io130
place_pad -row IO_WEST -location 975 p_io131
place_pad -row IO_WEST -location 1100 p_vccd_w0
place_pad -row IO_WEST -location 1187 p_io132
place_pad -row IO_WEST -location 1357 p_io133
place_pad -row IO_WEST -location 1465 p_vssd_w1
place_pad -row IO_WEST -location 1552 p_io134
place_pad -row IO_WEST -location 1739 p_io135
place_pad -row IO_WEST -location 1829 p_tdi
place_pad -row IO_WEST -location 1930 p_io136
place_pad -row IO_WEST -location 2121 p_io137
place_pad -row IO_WEST -location 2211 p_trstn
place_pad -row IO_WEST -location 2312 p_io138
place_pad -row IO_WEST -location 2503 p_io139
place_pad -row IO_WEST -location 2593 p_tdo
place_pad -row IO_EAST -location 204 -master $connect connect_e
place_pad -row IO_EAST -location 344 p_gpad0
place_pad -row IO_EAST -location 434 p_io140
place_pad -row IO_EAST -location 593 p_io141
place_pad -row IO_EAST -location 683 p_gpad1
place_pad -row IO_EAST -location 784 p_io142
place_pad -row IO_EAST -location 975 p_io143
place_pad -row IO_EAST -location 1065 p_gpad2
place_pad -row IO_EAST -location 1166 p_io144
place_pad -row IO_EAST -location 1305 p_vddio_e0
place_pad -row IO_EAST -location 1392 p_io145
place_pad -row IO_EAST -location 1548 p_io146
place_pad -row IO_EAST -location 1640 p_vssio_e1
place_pad -row IO_EAST -location 1739 p_io147
place_pad -row IO_EAST -location 1930 p_io148
place_pad -row IO_EAST -location 2020 p_gpad3
place_pad -row IO_EAST -location 2121 p_io149
place_pad -row IO_EAST -location 2261 p_gpad4
place_pad -row IO_EAST -location 2351 p_io150
place_pad -row IO_EAST -location 2503 p_io151
place_pad -row IO_EAST -location 2593 p_gpad5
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
