# OF130 tile constraints. Only the configuration chain is synchronous to cfg_clk (TCK). The routing and logic pins
# (e/w/n/s, nb, g, f_*) carry user signals whose timing is the fabric's (measured per delay class by arcs.tcl and
# used by of130/timing.py), so they get no input/output delay against cfg_clk: otherwise the hold fixer pads
# every routing path with delay cells. cfg_hold is a static mode bit (set and cleared by JTAG instructions while
# the chain does not shift). Design rules (slew, capacitance, fanout) still apply to every net.
create_clock [get_ports cfg_clk] -name cfg_clk -period $::env(CLOCK_PERIOD)
set_clock_uncertainty $::env(CLOCK_UNCERTAINTY_CONSTRAINT) [get_clocks cfg_clk]
set_clock_transition $::env(CLOCK_TRANSITION_CONSTRAINT) [get_clocks cfg_clk]
set io [expr $::env(CLOCK_PERIOD) * $::env(IO_DELAY_CONSTRAINT) / 100]
set_input_delay $io -clock cfg_clk [get_ports {cfg_in cfg_sh}]
set_output_delay $io -clock cfg_clk [get_ports cfg_out]
set_false_path -from [get_ports cfg_hold]
set_max_fanout $::env(MAX_FANOUT_CONSTRAINT) [current_design]
if { [info exists ::env(MAX_TRANSITION_CONSTRAINT)] } { set_max_transition $::env(MAX_TRANSITION_CONSTRAINT) [current_design] }
set drv [split $::env(SYNTH_DRIVING_CELL) "/"]
set_driving_cell -lib_cell [lindex $drv 0] -pin [lindex $drv 1] [all_inputs]
set_load [expr $::env(OUTPUT_CAP_LOAD) / 1000.0] [all_outputs]
set_timing_derate -early [expr 1 - $::env(TIME_DERATING_CONSTRAINT) / 100.0]
set_timing_derate -late [expr 1 + $::env(TIME_DERATING_CONSTRAINT) / 100.0]
