// Drive-mode check of the SkyWater gpiov2 pad model (sky130_ef_io__gpiov2_pad_wrapped from the PDK): for every DM code
// and OUT value, what the pad does with no external driver, against a weak external 1 and against a weak external 0.
// The chip top (of130/gen_chip.py) maps the I/O block's pull / keeper / output settings onto these codes.
`timescale 1ns/1ps
module tb;
    reg out = 0, oe_n = 1, inp_dis = 0, slow = 0, vtrip = 0;
    reg [2:0] dm = 3'b001;
    reg [1:0] ext = 2'd0;          // 0: nothing, 1: weak 1, 2: weak 0
    wire pad, in;
    assign (weak1, weak0) pad = ext == 2'd1 ? 1'b1 : ext == 2'd2 ? 1'b0 : 1'bz;
    wire one = 1'b1, zero = 1'b0;
    supply1 vddio, vdda, vccd, vswitch, vddio_q, vcchib;
    supply0 vssio, vssa, vssd, vssio_q;
    sky130_ef_io__gpiov2_pad_wrapped u (
        .PAD(pad), .IN(in), .OUT(out), .OE_N(oe_n), .INP_DIS(inp_dis), .DM(dm),
        .SLOW(slow), .VTRIP_SEL(vtrip), .IB_MODE_SEL(zero), .HLD_OVR(zero),
        .ANALOG_EN(zero), .ANALOG_SEL(zero), .ANALOG_POL(zero),
        .ENABLE_VDDIO(one), .ENABLE_H(one), .HLD_H_N(one), .ENABLE_VDDA_H(one), .ENABLE_INP_H(zero), .ENABLE_VSWITCH_H(zero),
        .TIE_HI_ESD(), .TIE_LO_ESD(), .IN_H(), .PAD_A_NOESD_H(), .PAD_A_ESD_0_H(), .PAD_A_ESD_1_H(),
        .AMUXBUS_A(), .AMUXBUS_B(),
        .VDDIO(vddio), .VDDIO_Q(vddio_q), .VDDA(vdda), .VCCD(vccd), .VSWITCH(vswitch), .VCCHIB(vcchib),
        .VSSA(vssa), .VSSD(vssd), .VSSIO_Q(vssio_q), .VSSIO(vssio));
    integer d, o, e, n;
    initial begin
        #100;
        for (d = 0; d < 8; d = d + 1)
            for (o = 0; o < 2; o = o + 1) begin
                dm = d; out = o; oe_n = 0;
                $write("DM=%b OUT=%0d OE_N=0:", dm, o);
                for (e = 0; e < 3; e = e + 1) begin ext = e; #50; $write("  ext%0d pad=%v in=%b", e, pad, in); end
                $write("\n");
            end
        dm = 3'b001; oe_n = 1;
        for (e = 0; e < 3; e = e + 1) begin ext = e; #50; $display("DM=001 OE_N=1 ext%0d pad=%v in=%b", e, pad, in); end
        inp_dis = 1; ext = 1; #50; $display("INP_DIS=1 ext1 in=%b", in);
        $finish;
    end
endmodule
