"""Chip top of OF130: the core inside a ring of SkyWater sky130_ef_io pads.

    python3 -m of130.gen_chip 8 6 64 12      -> rtl/of130_chip_8x6.v, rtl/of130_chip_64x12.v

Every I/O block drives one sky130_ef_io__gpiov2_pad_wrapped. The block's settings map onto the pad cell's own
hardware (drive modes checked against the PDK model in tb/tb_padcell.v):

    I/O block                         pad cell
    output enabled (out / tri / od)   DM = 110 (strong push-pull), OUT = pad_out, OE_N = 0
    pull-up                           DM = 010, OUT = 1, OE_N = 0   (5 kOhm to VDDIO, strong pull-down unused)
    pull-down                         DM = 011, OUT = 0, OE_N = 0   (5 kOhm to VSSIO)
    keeper (pull-up + pull-down)      DM = 111, OUT = IN, OE_N = 0  (weak push-pull fed back from the input buffer)
    none                              DM = 001, OE_N = 1            (input only)
    slow slew / input trip point      SLOW / VTRIP_SEL
    input disable                     INP_DIS, except with the keeper: it senses the pin through the pad's input
                                      buffer, so that stays on (the core still ignores the input)
Open drain is resolved in the core (pad_out = 0, pad_oe = not fab_out). The JTAG pins follow IEEE 1149.1: TMS, TDI
and TRST_N have pull-ups (an open input reads 1), TCK is a plain input, TDO a push-pull output. The six global pins
are inputs.

3.3 V control pins take the pad's own ESD-protected ties (ENABLE_H, ENABLE_VDDA_H, HLD_H_N high; ENABLE_INP_H,
ENABLE_VSWITCH_H low), 1.8 V constant pins a sky130_fd_sc_hd__conb_1 per pad, the scheme of the Caravel harness without
its power-on-reset cell: ENABLE_H is static high here, a product would drive it from a power-on reset in the VDDIO
domain.

pads(F) also gives the pad order along each side with the place the pad should take (the middle of the tile it
serves); flow/core/gen_config.py turns that into the pad ring script.
"""
import os
import sys

from . import arch as A

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JTAG = [("tck", "in"), ("tms", "pu"), ("tdi", "pu"), ("trst_n", "pu"), ("tdo", "out")]

# supply pads per side: (net, cell). The core ring takes vccd / vssd from the *_lvc pads; the I/O ring buses are fed
# by the vddio / vssio / vdda / vssa pads (VCCHIB and VSWITCH are shorted to VCCD and VDDIO by the connect slices).
SUPPLY_CELL = {"vccd": "sky130_ef_io__vccd_lvc_clamped_pad", "vssd": "sky130_ef_io__vssd_lvc_clamped_pad",
               "vddio": "sky130_ef_io__vddio_hvc_clamped_pad", "vssio": "sky130_ef_io__vssio_hvc_clamped_pad",
               "vdda": "sky130_ef_io__vdda_hvc_clamped_pad", "vssa": "sky130_ef_io__vssa_hvc_clamped_pad"}
SUPPLY_PIN = {"vccd": "VCCD_PAD", "vssd": "VSSD_PAD", "vddio": "VDDIO_PAD", "vssio": "VSSIO_PAD",
              "vdda": "VDDA_PAD", "vssa": "VSSA_PAD"}


def supplies(side, n_io):
    """Supply nets of one side, in order. One I/O supply pair per 16 signal pads (simultaneous switching) and one or two
    core pairs on the long sides; a side with up to 12 I/O blocks gets one pair: the core pair on the west, an I/O pair
    elsewhere. VDDA on the north side, VSSA on the south side."""
    analog = {"N": ["vdda"], "S": ["vssa"]}.get(side, [])     # the pads' analog ring buses
    if n_io <= 12:
        return (["vccd", "vssd"] if side == "W" else ["vddio", "vssio"]) + analog
    io_pairs = max(1, round(n_io / 16))
    core_pairs = 1 if n_io <= 32 else 2
    s = []
    for i in range(max(io_pairs, core_pairs)):
        if i < io_pairs:
            s += ["vddio", "vssio"]
        if i < core_pairs:
            s += ["vccd", "vssd"]
    return s + analog


def pads(F):
    """Per side (S, N, W, E): the pads from the low to the high coordinate as dicts
    {name, kind (io / jtag / gpad / supply), index or net, ref (tile coordinate along the side or None)}."""
    side_of = {"B": "S", "T": "N", "L": "W", "R": "E"}
    io = {s: [] for s in "SNWE"}
    for p, (sd, k) in enumerate(F.pads):
        io[side_of[sd]].append({"name": f"p_io{p}", "kind": "io", "index": p, "ref": k})
    extra = {"S": [], "N": [], "W": [], "E": []}
    extra["W"] = [{"name": f"p_{n.replace('_', '')}", "kind": "jtag", "index": n, "mode": m, "ref": None} for n, m in JTAG]
    extra["E"] = [{"name": f"p_gpad{g}", "kind": "gpad", "index": g, "ref": None} for g in range(A.NG)]
    out = {}
    for s in "SNWE":
        sup = [{"name": f"p_{net}_{s.lower()}{i}", "kind": "supply", "net": net, "ref": None}
               for i, net in enumerate(supplies(s, len(io[s])))]
        # signal extras on the outside, supplies in the middle: a vccd / vssd pad near a die corner would lie beyond
        # the core ring, and pdngen would not strap it
        sig = extra[s]
        h = len(sig) // 2
        out[s] = {"io": io[s], "extra": sig[:h] + sup + sig[h:]}
    return out


def _gpio(name, pad_net, dm, out, oe_n, inp_dis, slow, vtrip, in_net):
    z = f"{name}_zero"
    return f"""    wire {name}_hv1, {name}_hv0, {name}_one, {name}_zero;
    (* keep *) sky130_fd_sc_hd__conb_1 {name}_tie (.HI({name}_one), .LO({name}_zero));
    sky130_ef_io__gpiov2_pad_wrapped {name} (
`ifdef USE_POWER_PINS
        `OF130_RING_BUSES,
`endif
        .PAD({pad_net}), .IN({in_net}), .OUT({out}), .OE_N({oe_n}), .INP_DIS({inp_dis}), .DM({dm}),
        .SLOW({slow}), .VTRIP_SEL({vtrip}), .IB_MODE_SEL({z}), .HLD_OVR({z}),
        .ANALOG_EN({z}), .ANALOG_SEL({z}), .ANALOG_POL({z}), .ENABLE_VDDIO({name}_one),
        .TIE_HI_ESD({name}_hv1), .TIE_LO_ESD({name}_hv0),
        .ENABLE_H({name}_hv1), .ENABLE_VDDA_H({name}_hv1), .HLD_H_N({name}_hv1),
        .ENABLE_INP_H({name}_hv0), .ENABLE_VSWITCH_H({name}_hv0),
        .IN_H(), .PAD_A_NOESD_H(), .PAD_A_ESD_0_H(), .PAD_A_ESD_1_H(), .AMUXBUS_A(), .AMUXBUS_B());
"""


def chip_rtl(w, h):
    F = A.Fabric(w, h)
    NP, NG = F.npads, A.NG
    P = pads(F)
    sup = [e for s in "SNWE" for e in P[s]["extra"] if e["kind"] == "supply"]
    L = [f"// OF130 chip {w} x {h}: of130_core_{w}x{h} inside a ring of SkyWater sky130_ef_io pads. Generated by of130/gen_chip.py.",
         f"//   {NP} I/O block pads, 5 JTAG pads, {NG} global input pads (sky130_ef_io__gpiov2_pad_wrapped), {len(sup)} supply pads",
         "// Pad modes: see of130/gen_chip.py. Supply nets exist with USE_POWER_PINS (power-aware views and the pad models);",
         "// the ring buses run through the pad cells by abutment, VCCHIB and VSWITCH are shorted to VCCD and VDDIO by the",
         "// connect slices that the pad ring script places.",
         "`default_nettype none",
         "`ifdef USE_POWER_PINS",
         "`define OF130_RING_BUSES .VDDIO(vddio), .VDDIO_Q(vddio_q), .VDDA(vdda), .VCCD(vccd), .VSWITCH(vddio), \\",
         "    .VCCHIB(vccd), .VSSA(vssa), .VSSD(vssd), .VSSIO_Q(vssio_q), .VSSIO(vssio)",
         "`endif",
         "// The PAD pin of the pad cell is bidirectional, also where the pad is used as an input.",
         "// verilator lint_off ASSIGNIN",
         f"module of130_chip_{w}x{h} (",
         "`ifdef USE_POWER_PINS",
         "    inout  wire " + ", ".join(f"{e['net']}_{e['name'].split('_')[-1]}" for e in sup) + ",",
         "`endif",
         "    input  wire tck, input wire tms, input wire tdi, input wire trst_n, output wire tdo,",
         f"    input  wire [{NG - 1}:0] gpad,",
         f"    inout  wire [{NP - 1}:0] io",
         ");",
         "`ifdef USE_POWER_PINS",
         "    wire vccd, vssd, vddio, vssio, vdda, vssa, vddio_q, vssio_q;",
         "`endif",
         "    wire c_tck, c_tms, c_tdi, c_trst_n, c_tdo;",
         f"    wire [{NG - 1}:0] c_gpad;",
         f"    wire [{NP - 1}:0] c_in, c_out, c_oe, c_pu, c_pd, c_slow, c_vtrip, c_dis;",
         f"    of130_core_{w}x{h} u_core (.tck(c_tck), .tms(c_tms), .tdi(c_tdi), .trst_n(c_trst_n), .tdo(c_tdo), .gpad(c_gpad),",
         "        .pad_in(c_in), .pad_out(c_out), .pad_oe(c_oe), .pad_pu(c_pu), .pad_pd(c_pd), .pad_slow(c_slow),",
         "        .pad_vtrip(c_vtrip), .pad_inp_dis(c_dis));",
         ""]
    for n, m in JTAG:
        name = f"p_{n.replace('_', '')}"
        z, o = f"{name}_zero", f"{name}_one"
        if m == "out":
            L.append(_gpio(name, n, f"{{{o}, {o}, {z}}}", f"c_{n}", z, o, z, z, ""))
        elif m == "pu":
            L.append(_gpio(name, n, f"{{{z}, {o}, {z}}}", o, z, z, z, z, f"c_{n}"))
        else:
            L.append(_gpio(name, n, f"{{{z}, {z}, {o}}}", z, o, z, z, z, f"c_{n}"))
    for g in range(NG):
        name = f"p_gpad{g}"
        z, o = f"{name}_zero", f"{name}_one"
        L.append(_gpio(name, f"gpad[{g}]", f"{{{z}, {z}, {o}}}", z, o, z, z, z, f"c_gpad[{g}]"))
    for p in range(NP):
        name = f"p_io{p}"
        L.append(f"    // I/O block {p} ({F.pads[p][0]}{F.pads[p][1]})\n"
                 f"    wire {name}_keep = c_pu[{p}] & c_pd[{p}];\n"
                 f"    wire [2:0] {name}_dm = c_oe[{p}] ? 3'b110 : {name}_keep ? 3'b111 : c_pu[{p}] ? 3'b010 : c_pd[{p}] ? 3'b011 : 3'b001;\n"
                 f"    wire {name}_oe_n = ~(c_oe[{p}] | c_pu[{p}] | c_pd[{p}]);\n"
                 f"    wire {name}_o = c_oe[{p}] ? c_out[{p}] : {name}_keep ? c_in[{p}] : c_pu[{p}];")
        L.append(f"    wire {name}_dis = c_dis[{p}] & ~{name}_keep;   // a keeper senses through the input buffer")
        L.append(_gpio(name, f"io[{p}]", f"{name}_dm", f"{name}_o", f"{name}_oe_n", f"{name}_dis",
                       f"c_slow[{p}]", f"c_vtrip[{p}]", f"c_in[{p}]"))
    L.append("`ifdef USE_POWER_PINS")
    for e in sup:
        L.append(f"    (* keep *) {SUPPLY_CELL[e['net']]} {e['name']} (`OF130_RING_BUSES, "
                 f".{SUPPLY_PIN[e['net']]}({e['net']}_{e['name'].split('_')[-1]}));")
    L.append("`else")
    for e in sup:
        L.append(f"    (* keep *) {SUPPLY_CELL[e['net']]} {e['name']} ();")
    L.append("`endif")
    L.append("endmodule")
    L.append("// verilator lint_on ASSIGNIN")
    L.append("`default_nettype wire")
    return "\n".join(L) + "\n"


def probe_vh(w, h):
    """Hierarchical probes of the I/O pad cells' control pins for tb/tb_chip.v."""
    F = A.Fabric(w, h)
    L = []
    for p in range(F.npads):
        for sig, pin in (("dm", "DM"), ("slow", "SLOW"), ("vtrip", "VTRIP_SEL"), ("dis", "INP_DIS")):
            if sig == "dm":
                L.append(f"assign pr_dm[{3 * p + 2}:{3 * p}] = dut.p_io{p}.{pin};")
            else:
                L.append(f"assign pr_{sig}[{p}] = dut.p_io{p}.{pin};")
    return "\n".join(L) + "\n"


def main(argv):
    sizes = [int(a) for a in argv] or [8, 6, 64, 12]
    for w, h in zip(sizes[0::2], sizes[1::2]):
        f = os.path.join(ROOT, "rtl", f"of130_chip_{w}x{h}.v")
        open(f, "w").write(chip_rtl(w, h))
        os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
        open(os.path.join(ROOT, "build", f"chip_probe_{w}x{h}.vh"), "w").write(probe_vh(w, h))
        sup = [e for s in "SNWE" for e in pads(A.Fabric(w, h))[s]["extra"] if e["kind"] == "supply"]
        open(os.path.join(ROOT, "build", f"chip_supply_ports_{w}x{h}.vh"), "w").write(
            "".join(f".{e['net']}_{e['name'].split('_')[-1]}({'s_lo' if e['net'].startswith('vss') else 's_hi'}), " for e in sup) + "\n")
        P = pads(A.Fabric(w, h))
        print(f"of130_chip_{w}x{h}: " + ", ".join(f"{s} {len(P[s]['io'])} I/O + {len(P[s]['extra'])} other" for s in "SNWE"))


if __name__ == "__main__":
    main(sys.argv[1:])
