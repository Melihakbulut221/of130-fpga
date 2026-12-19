// OF130 device bench: everything goes through the JTAG port, as on a real part.
//   1. TAP reset, read IDCODE and check it
//   2. ISC_ENABLE, CFG_SHIFT: shift the bitstream in, shift it again and compare TDO (read-back), ISC_DISABLE
//   3. check the static pad-cell controls (.ioc), then apply the vectors (.vec) and compare pad_out / pad_oe
// Compile with -DCORE=of130_core_WxH -DNP=<pads> -DNBITS=<chain bits>; run with +bits=<f> +vec=<f> +ioc=<f>.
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
    reg tck = 0, tms = 1, tdi = 0, trst_n = 1;
    wire tdo;
    reg [5:0] gpad = 0;
    reg [`NP-1:0] pad_in = 0;
    wire [`NP-1:0] pad_out, pad_oe, pad_pu, pad_pd, pad_slow, pad_vtrip, pad_inp_dis;
    `CORE dut (.tck(tck), .tms(tms), .tdi(tdi), .trst_n(trst_n), .tdo(tdo), .gpad(gpad), .pad_in(pad_in),
               .pad_out(pad_out), .pad_oe(pad_oe), .pad_pu(pad_pu), .pad_pd(pad_pd), .pad_slow(pad_slow),
               .pad_vtrip(pad_vtrip), .pad_inp_dis(pad_inp_dis));
    reg bits [0:`NBITS-1];
    reg [1023:0] fbits, fvec, fioc;
    integer i, fd, r, n, errs, rb, cerr;
    reg [5:0] g;
    reg [`NP-1:0] p, e, eo, c_pu, c_pd, c_slow, c_vtrip, c_dis;
    reg [31:0] id;
    reg [3:0] irv;
    reg o;

    task clk(input m, input d);    // one TCK: TDO sampled before the rising edge
        begin tms = m; tdi = d; #(`HC) o = tdo; tck = 1; #(`HC) tck = 0; end
    endtask
    task load_ir(input [3:0] v);
        integer k;
        begin
            clk(1, 0); clk(1, 0); clk(0, 0); clk(0, 0);                 // RTI -> Select-DR -> Select-IR -> Capture -> Shift
            for (k = 0; k < 4; k = k + 1) clk(k == 3, v[k]);            // last bit -> Exit1-IR
            clk(1, 0); clk(0, 0);                                       // Update-IR -> RTI
        end
    endtask
    task enter_shift_dr;
        begin clk(1, 0); clk(0, 0); clk(0, 0); end                      // RTI -> Select-DR -> Capture-DR -> Shift-DR
    endtask
    task leave_dr;
        begin clk(1, 0); clk(0, 0); end                                 // Exit1 -> Update-DR -> RTI
    endtask

    initial begin
        if (!$value$plusargs("bits=%s", fbits) || !$value$plusargs("vec=%s", fvec) || !$value$plusargs("ioc=%s", fioc)) begin
            $display("FAIL usage: +bits=<file> +vec=<file> +ioc=<file>"); $finish;
        end
        $readmemb(fbits, bits);
        #(`HC) trst_n = 0;                                            // a real TRST pulse: the netlist's reset is edge-triggered
        #(`HC) trst_n = 1;
        for (i = 0; i < 5; i = i + 1) clk(1, 0);
        clk(0, 0);                                                      // Run-Test/Idle
        // IDCODE is selected after reset
        enter_shift_dr;
        for (i = 0; i < 32; i = i + 1) begin clk(i == 31, 0); id[i] = o; end
        leave_dr;
        load_ir(4'b1000);                                               // ISC_ENABLE
        load_ir(4'b1010);                                               // CFG_SHIFT
        enter_shift_dr;
        for (i = 0; i < `NBITS; i = i + 1) clk(i == `NBITS - 1, bits[i]);
        leave_dr;
        rb = 0;
`ifndef NO_READBACK
        enter_shift_dr;
        for (i = 0; i < `NBITS; i = i + 1) begin clk(i == `NBITS - 1, bits[i]); if (o !== bits[i]) rb = rb + 1; end
        leave_dr;
`endif
        load_ir(4'b1001);                                               // ISC_DISABLE: the device runs
        #(`TG);
        cerr = 0;
        fd = $fopen(fioc, "r");
        r = $fscanf(fd, "%b %b %b %b %b\n", c_pu, c_pd, c_slow, c_vtrip, c_dis);
        $fclose(fd);
        if (r != 5 || pad_pu !== c_pu || pad_pd !== c_pd || pad_slow !== c_slow || pad_vtrip !== c_vtrip || pad_inp_dis !== c_dis) begin
            cerr = 1; $display("  pad controls differ: pu %b pd %b slow %b vtrip %b dis %b", pad_pu, pad_pd, pad_slow, pad_vtrip, pad_inp_dis);
        end
        n = 0; errs = 0;
        fd = $fopen(fvec, "r");
        while (!$feof(fd)) begin
            r = $fscanf(fd, "%b %b %b %b\n", g, p, e, eo);
            if (r == 4) begin
                gpad = g;         // global pins first, then pads (see of130/golden.py)
                #(`TG) pad_in = p;
                #(`TS);
                if ((pad_oe !== eo) || (((pad_out ^ e) & eo) != 0)) begin
                    errs = errs + 1;
                    if (errs <= 5) $display("  step %0d: gpad %b out %b want %b, oe %b want %b", n, g, pad_out & eo, e & eo, pad_oe, eo);
                end
                n = n + 1;
            end
        end
        if (id !== 32'h10130001) $display("  IDCODE %h", id);
`ifdef NO_READBACK
        if (errs == 0 && cerr == 0 && n > 0 && id === 32'h10130001) $display("PASS %0d steps, idcode ok (no readback)", n);
`else
        if (errs == 0 && cerr == 0 && rb == 0 && n > 0 && id === 32'h10130001) $display("PASS %0d steps, idcode + readback ok", n);
`endif
        else $display("FAIL %0d of %0d steps wrong, %0d readback bits wrong, controls %0d, idcode %h", errs, n, rb, cerr, id);
        $finish;
    end
endmodule
