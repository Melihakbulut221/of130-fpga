// 4-bit ALU (combinational): add, subtract, and, or, xor, shift left, compare
module alu4 (input [3:0] a, input [3:0] b, input [2:0] op, output reg [3:0] y, output reg c, output z);
    always @* begin
        c = 1'b0;
        case (op)
            3'd0: {c, y} = a + b;
            3'd1: {c, y} = {1'b0, a} - {1'b0, b};
            3'd2: y = a & b;
            3'd3: y = a | b;
            3'd4: y = a ^ b;
            3'd5: {c, y} = {a, 1'b0};
            3'd6: y = {3'b000, a < b};
            default: y = ~a;
        endcase
    end
    assign z = (y == 4'd0);
endmodule
