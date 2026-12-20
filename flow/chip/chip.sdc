# OF130 chip constraints: flow/core/core.sdc moved out to the bond pads. TCK clocks the JTAG TAP and the configuration
# chain; the I/O and global pads carry user signals, whose timing is the fabric's (of130/timing.py): no delays on
# them. TCK comes in through a pad and a clock tree across the core; JTAG runs at up to 10 MHz on the padded chip.
create_clock [get_ports tck] -name tck -period $::env(CLOCK_PERIOD)
set_clock_uncertainty $::env(CLOCK_UNCERTAINTY_CONSTRAINT) [get_clocks tck]
set_clock_transition $::env(CLOCK_TRANSITION_CONSTRAINT) [get_clocks tck]
# IEEE 1149.1: the host changes TMS and TDI on the falling edge of TCK, the TAP samples them on the rising edge; TDO
# leaves on the falling edge and the host samples it on the next rising edge. 10 ns of each half period are the
# board's and the host's.
set_input_delay 10 -clock tck -clock_fall [get_ports {tms tdi}]
set_output_delay 10 -clock tck [get_ports tdo]
set_false_path -from [get_ports trst_n]
set_max_fanout $::env(MAX_FANOUT_CONSTRAINT) [current_design]
if { [info exists ::env(MAX_TRANSITION_CONSTRAINT)] } { set_max_transition $::env(MAX_TRANSITION_CONSTRAINT) [current_design] }
# board side of the pads (assumptions): 0.5 ns edges into the pins, 5 pF on every pin the chip drives
set_input_transition 0.5 [all_inputs]
set_load 5.0 [all_outputs]
set_timing_derate -early [expr 1 - $::env(TIME_DERATING_CONSTRAINT) / 100.0]
set_timing_derate -late [expr 1 + $::env(TIME_DERATING_CONSTRAINT) / 100.0]
