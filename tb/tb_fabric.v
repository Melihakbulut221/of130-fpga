// Loads a bitstream into an OF130 fabric through the configuration chain, reads it back,
// then applies test vectors and compares the pad outputs and output enables.
// Compile with -DFABRIC=of130_fabric_WxH -DNP=<pads> -DNBITS=<chain bits>; run with +bits=<file> +vec=<file>.
`timescale 1ns/1ps
`ifdef GLS
`define HC 20
`define TG 100
`define TS 900
`else
`define HC 1
`define TG 5
`define TS 10
`endif
module tb;
    reg cfg_clk = 0, cfg_en = 0, cfg_in = 0;
    wire cfg_out;
    reg [5:0] gin = 0;
    reg [`NP-1:0] pad_in = 0;
    wire [`NP-1:0] pad_out, pad_oe;
    `FABRIC dut (.cfg_clk(cfg_clk), .cfg_en(cfg_en), .cfg_in(cfg_in), .cfg_out(cfg_out),
                 .gin(gin), .pad_in(pad_in), .pad_out(pad_out), .pad_oe(pad_oe));
    reg bits [0:`NBITS-1];
    reg [1023:0] fbits, fvec;
    integer i, fd, r, n, errs, rb;
    reg [5:0] g;
    reg [`NP-1:0] p, e, m;
    initial begin
        if (!$value$plusargs("bits=%s", fbits) || !$value$plusargs("vec=%s", fvec)) begin
            $display("FAIL usage: +bits=<file> +vec=<file>"); $finish;
        end
        $readmemb(fbits, bits);
        cfg_en = 1;
        for (i = 0; i < `NBITS; i = i + 1) begin cfg_in = bits[i]; #(`HC) cfg_clk = 1; #(`HC) cfg_clk = 0; end
        // read back: shifting the same stream in again must push the loaded one out, first bit first
        rb = 0;
`ifndef NO_READBACK
        for (i = 0; i < `NBITS; i = i + 1) begin
            if (cfg_out !== bits[i]) rb = rb + 1;
            cfg_in = bits[i]; #(`HC) cfg_clk = 1; #(`HC) cfg_clk = 0;
        end
`endif
        #(`HC) cfg_en = 0;
        #(`TG);
        n = 0; errs = 0;
        fd = $fopen(fvec, "r");
        while (!$feof(fd)) begin
            r = $fscanf(fd, "%b %b %b %b\n", g, p, e, m);
            if (r == 4) begin
                gin = g;          // globals first, then pads (see of130/golden.py)
                #(`TG) pad_in = p;
                #(`TS);
                if ((((pad_out ^ e) & m) != 0) || (pad_oe !== m)) begin
                    errs = errs + 1;
                    if (errs <= 5) $display("  step %0d: gin %b got %b want %b (mask %b, oe %b)", n, g, pad_out & m, e, m, pad_oe);
                end
                n = n + 1;
            end
        end
`ifdef NO_READBACK
        if (errs == 0 && n > 0) $display("PASS %0d steps (no readback)", n);
`else
        if (errs == 0 && rb == 0 && n > 0) $display("PASS %0d steps, readback ok", n);
`endif
        else $display("FAIL %0d of %0d steps wrong, %0d readback bits wrong", errs, n, rb);
        $finish;
    end
endmodule
