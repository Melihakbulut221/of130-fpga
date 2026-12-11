// UART transmitter, 8N1, one bit every 4 clocks
module uart_tx (input clk, input rst_n, input start, input [7:0] data, output tx, output busy);
    reg [3:0] bitn;
    reg [1:0] div;
    reg [8:0] sh;
    reg run;
    always @(posedge clk or negedge rst_n)
        if (!rst_n) begin run <= 1'b0; sh <= 9'h1ff; bitn <= 4'd0; div <= 2'd0; end
        else if (!run) begin
            if (start) begin run <= 1'b1; sh <= {data, 1'b0}; bitn <= 4'd0; div <= 2'd0; end
        end else begin
            div <= div + 2'd1;
            if (div == 2'd3) begin
                sh <= {1'b1, sh[8:1]};
                bitn <= bitn + 4'd1;
                if (bitn == 4'd9) run <= 1'b0;
            end
        end
    assign tx = sh[0];
    assign busy = run;
endmodule
