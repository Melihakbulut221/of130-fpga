# OF130 core constraints. TCK clocks the JTAG TAP and the whole configuration chain (tiles, I/O blocks, CCC-GL).
# The pad and global pins carry user signals: their timing is the fabric's (of130/timing.py), so they get no
# delays against TCK. trst_n is asynchronous; hold, the I/O block and CCC-GL settings are static while the device runs.
create_clock [get_ports tck] -name tck -period $::env(CLOCK_PERIOD)
set_clock_uncertainty $::env(CLOCK_UNCERTAINTY_CONSTRAINT) [get_clocks tck]
set_clock_transition $::env(CLOCK_TRANSITION_CONSTRAINT) [get_clocks tck]
set io [expr $::env(CLOCK_PERIOD) * $::env(IO_DELAY_CONSTRAINT) / 100]
# IEEE 1149.1: the host changes TMS and TDI on the falling edge of TCK and the TAP samples them on the rising edge, which
# leaves half a period of hold margin; timed against the rising edge, the 11 mm clock tree made them hold violations
set_input_delay $io -clock tck -clock_fall [get_ports {tms tdi}]
# TDO leaves the TAP on the falling edge of TCK and the host samples it on the next rising edge (IEEE 1149.1): half a
# period, from which the TCK tree across the 11.3 mm die takes about 15.6 ns at ss. 5 ns are left to the board and the
# host's input setup; with the generic 20 % of the period (10 ns) the 64 x 12 core missed by 2.2 ns
set_output_delay 5 -clock tck [get_ports tdo]
set_false_path -from [get_ports trst_n]
set_max_fanout $::env(MAX_FANOUT_CONSTRAINT) [current_design]
if { [info exists ::env(MAX_TRANSITION_CONSTRAINT)] } { set_max_transition $::env(MAX_TRANSITION_CONSTRAINT) [current_design] }
set drv [split $::env(SYNTH_DRIVING_CELL) "/"]
set_driving_cell -lib_cell [lindex $drv 0] -pin [lindex $drv 1] [all_inputs]
set_load [expr $::env(OUTPUT_CAP_LOAD) / 1000.0] [all_outputs]
set_timing_derate -early [expr 1 - $::env(TIME_DERATING_CONSTRAINT) / 100.0]
set_timing_derate -late [expr 1 + $::env(TIME_DERATING_CONSTRAINT) / 100.0]
