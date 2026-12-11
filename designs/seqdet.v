// Moore sequence detector for 1011 (overlapping) with a 3-bit match counter
module seqdet (input clk, input rst_n, input x, output hit, output [2:0] count);
    reg [2:0] s;
    reg [2:0] n;
    always @(posedge clk or negedge rst_n)
        if (!rst_n) begin s <= 3'd0; n <= 3'd0; end
        else begin
            case (s)
                3'd0: s <= x ? 3'd1 : 3'd0;
                3'd1: s <= x ? 3'd1 : 3'd2;
                3'd2: s <= x ? 3'd3 : 3'd0;
                3'd3: s <= x ? 3'd4 : 3'd2;
                default: s <= x ? 3'd1 : 3'd2;
            endcase
            if (s == 3'd3 && x) n <= n + 3'd1;
        end
    assign hit = (s == 3'd4);
    assign count = n;
endmodule
