# Placement and routing see the sign-off constraints (core.sdc) with a tighter transition limit: there is no repair
# after detailed routing, and the mini core came out of routing with one net 20 ps over the 0.75 ns sign-off limit at ss.
source [file join [file dirname [info script]] core.sdc]
set_max_transition 0.55 [current_design]
# fanout limit 8 while placing and routing: the 64 x 12 run ended with 7 drivers at 11-12 loads against the sign-off 10
set_max_fanout 8 [current_design]
