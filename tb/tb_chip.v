// OF130 chip bench: the padded chip (rtl/of130_chip_WxH.v) with the SkyWater pad models of the PDK, driven only at
// its bond pads.
//   1. TAP reset through the TRST_N pad, IDCODE, bitstream in and read back through the TCK / TMS / TDI / TDO pads
//   2. the pad cells' controls (drive mode, SLOW, VTRIP_SEL, INP_DIS) against the I/O block settings (.ioc)
//   3. the vectors (.vec) at the I/O pins: the bench drives the pins the device does not drive, and checks the pins it
//      drives; a pin the device drives against the bench reads x and counts as an error
//   4. pins left floating: a pin with a pull-up must read 1, with a pull-down 0, with a keeper the last value
// Compile with -DUSE_POWER_PINS -DFUNCTIONAL -DCHIP=of130_chip_WxH -DNP=<pads> -DNBITS=<chain bits>
// -DPROBE="build/chip_probe_WxH.vh" -DSUPPLY_PORTS="build/chip_supply_ports_WxH.vh"; run with +bits=<f> +vec=<f> +ioc=<f>.
`timescale 1ns/1ps
`define HC 25
`define TG 100
`define TS 200
module tb;
    reg tck = 0, tms = 1, tdi = 0, trst_n = 1;
    wire tdo;
    reg [5:0] gpad = 0;
    reg [`NP-1:0] drv = {`NP{1'b1}}, val = 0;     // pins the bench drives, and with what
    wire [`NP-1:0] io;
`ifdef USE_POWER_PINS
    supply1 s_hi;
    supply0 s_lo;
`endif
    genvar k;
    generate for (k = 0; k < `NP; k = k + 1) begin : g_pin
        assign io[k] = drv[k] ? val[k] : 1'bz;
    end endgenerate
    `CHIP dut (
`ifdef USE_POWER_PINS
        `include `SUPPLY_PORTS
`endif
        .tck(tck), .tms(tms), .tdi(tdi), .trst_n(trst_n), .tdo(tdo), .gpad(gpad), .io(io));
    wire [3*`NP-1:0] pr_dm;
    wire [`NP-1:0] pr_slow, pr_vtrip, pr_dis;
    `include `PROBE
    reg bits [0:`NBITS-1];
    reg [1023:0] fbits, fvec, fioc;
    integer i, fd, r, n, errs, rb, cerr, ferr, nf;
    reg [5:0] g;
    reg [`NP-1:0] p, e, eo, c_pu, c_pd, c_slow, c_vtrip, c_dis, last;
    reg [31:0] id;
    reg o;
    reg [2:0] dm;

    task clk(input m, input d);
        begin tms = m; tdi = d; #(`HC) o = tdo; tck = 1; #(`HC) tck = 0; end
    endtask
    task load_ir(input [3:0] v);
        integer j;
        begin
            clk(1, 0); clk(1, 0); clk(0, 0); clk(0, 0);
            for (j = 0; j < 4; j = j + 1) clk(j == 3, v[j]);
            clk(1, 0); clk(0, 0);
        end
    endtask
    task enter_shift_dr; begin clk(1, 0); clk(0, 0); clk(0, 0); end endtask
    task leave_dr; begin clk(1, 0); clk(0, 0); end endtask

    initial begin
        if (!$value$plusargs("bits=%s", fbits) || !$value$plusargs("vec=%s", fvec) || !$value$plusargs("ioc=%s", fioc)) begin
            $display("FAIL usage: +bits=<file> +vec=<file> +ioc=<file>"); $finish;
        end
        $readmemb(fbits, bits);
        #200;                                                            // the pad models wake up
        #(`HC) trst_n = 0;
        #(`HC) trst_n = 1;
        for (i = 0; i < 5; i = i + 1) clk(1, 0);
        clk(0, 0);
        enter_shift_dr;
        for (i = 0; i < 32; i = i + 1) begin clk(i == 31, 0); id[i] = o; end
        leave_dr;
        load_ir(4'b1000);
        load_ir(4'b1010);
        enter_shift_dr;
        for (i = 0; i < `NBITS; i = i + 1) clk(i == `NBITS - 1, bits[i]);
        leave_dr;
        rb = 0;
        enter_shift_dr;
        for (i = 0; i < `NBITS; i = i + 1) begin clk(i == `NBITS - 1, bits[i]); if (o !== bits[i]) rb = rb + 1; end
        leave_dr;
        load_ir(4'b1001);
        #(`TG);
        // pad cell controls
        cerr = 0;
        fd = $fopen(fioc, "r");
        r = $fscanf(fd, "%b %b %b %b %b\n", c_pu, c_pd, c_slow, c_vtrip, c_dis);
        $fclose(fd);
        if (r != 5 || pr_slow !== c_slow || pr_vtrip !== c_vtrip || pr_dis !== (c_dis & ~(c_pu & c_pd))) cerr = cerr + 1;
        for (i = 0; i < `NP; i = i + 1) begin
            dm = pr_dm[3 * i +: 3];
            if (dm !== 3'b110 && dm !== (c_pu[i] & c_pd[i] ? 3'b111 : c_pu[i] ? 3'b010 : c_pd[i] ? 3'b011 : 3'b001)) begin
                cerr = cerr + 1;
                if (cerr <= 5) $display("  pad %0d: drive mode %b with pull-up %b pull-down %b", i, dm, c_pu[i], c_pd[i]);
            end
        end
        // vectors
        n = 0; errs = 0;
        fd = $fopen(fvec, "r");
        while (!$feof(fd)) begin
            r = $fscanf(fd, "%b %b %b %b\n", g, p, e, eo);
            if (r == 4) begin
                gpad = g;
                #(`TG) val = p; drv = ~eo;
                #(`TS);
                if (((io ^ e) & eo) != 0 || ((io ^ p) & ~eo) != 0 || ^io === 1'bx) begin
                    errs = errs + 1;
                    if (errs <= 5) $display("  step %0d: pins %b, want out %b (where %b), in %b", n, io, e, eo, p);
                end
                last = io;
                n = n + 1;
            end
        end
        $fclose(fd);
        // floating pins: drive every pin with a pull or a keeper against it (a keeper to 1, then to 0), release it,
        // and read what the pad holds; the other pins stay driven (a floating input reads x and would spread)
        ferr = 0; nf = 0;
        for (r = 0; r < 2; r = r + 1) begin
            val = (val & ~(c_pu | c_pd)) | ((c_pd & ~c_pu) | (c_pu & c_pd & {`NP{r == 0}}));
            drv = drv | (~eo & (c_pu | c_pd));
            #(`TS);
            drv = drv & ~(~eo & (c_pu | c_pd));
            #(`TS);
            for (i = 0; i < `NP; i = i + 1)
                if (!eo[i] && (c_pu[i] || c_pd[i])) begin
                    nf = nf + 1;
                    if ((c_pu[i] && c_pd[i] && io[i] !== (r == 0)) || (c_pu[i] && !c_pd[i] && io[i] !== 1'b1) ||
                        (!c_pu[i] && c_pd[i] && io[i] !== 1'b0)) begin
                        ferr = ferr + 1;
                        if (ferr <= 5) $display("  floating pad %0d reads %b (pull-up %b, pull-down %b, phase %0d)", i, io[i], c_pu[i], c_pd[i], r);
                    end
                end
        end
        if (id !== 32'h10130001) $display("  IDCODE %h", id);
        if (errs == 0 && cerr == 0 && rb == 0 && ferr == 0 && n > 0 && id === 32'h10130001)
            $display("PASS %0d steps, idcode + readback + pad modes ok, %0d floating pin checks", n, nf);
        else $display("FAIL %0d of %0d steps wrong, %0d readback bits wrong, controls %0d, floating %0d of %0d checks, idcode %h",
                      errs, n, rb, cerr, ferr, nf, id);
        $finish;
    end
endmodule
