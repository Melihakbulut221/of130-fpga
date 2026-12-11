// 8-bit PWM: free-running counter compared with a duty register loaded from 4 input bits
module pwm8 (input clk, input rst_n, input ld, input [3:0] duty, output pwm, output wrap);
    reg [7:0] cnt, d;
    always @(posedge clk or negedge rst_n)
        if (!rst_n) begin cnt <= 8'd0; d <= 8'd0; end
        else begin
            cnt <= cnt + 8'd1;
            if (ld) d <= {duty, 4'b0000};
        end
    assign pwm = cnt < d;
    assign wrap = &cnt;
endmodule
