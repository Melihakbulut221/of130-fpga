// 8-bit counter with enable and asynchronous active-low reset
module counter8 (input clk, input rst_n, input en, output [7:0] q);
    reg [7:0] c;
    always @(posedge clk or negedge rst_n)
        if (!rst_n) c <= 8'd0;
        else if (en) c <= c + 8'd1;
    assign q = c;
endmodule
