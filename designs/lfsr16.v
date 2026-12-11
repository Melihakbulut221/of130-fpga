// 16-bit Fibonacci LFSR (taps 16, 14, 13, 11) with load and asynchronous active-high reset
module lfsr16 (input clk, input rst, input load, input [3:0] seed, output [15:0] q, output tap);
    reg [15:0] r;
    wire fb = r[15] ^ r[13] ^ r[12] ^ r[10];
    always @(posedge clk or posedge rst)
        if (rst) r <= 16'hACE1;
        else if (load) r <= {12'h000, seed} | 16'h0001;
        else r <= {r[14:0], fb};
    assign q = r;
    assign tap = fb;
endmodule
