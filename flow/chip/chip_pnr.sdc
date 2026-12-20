# Placement and routing see the chip's sign-off constraints with the tighter limits of the core (flow/core/core_pnr.sdc).
source [file join [file dirname [info script]] chip.sdc]
set_max_transition 0.55 [current_design]
set_max_fanout 8 [current_design]
