# Placement and routing see the sign-off constraints (core.sdc) with a tighter transition limit: there is no repair
# after detailed routing, and the mini core came out of routing with one net 20 ps over the 0.75 ns sign-off limit at ss.
source [file join [file dirname [info script]] core.sdc]
set_max_transition 0.55 [current_design]
