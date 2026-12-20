// The one standard cell the chip top instantiates itself, for simulations that use the PDK pad models (those need
// USE_POWER_PINS, under which the PDK's standard-cell models would want power pins too).
module sky130_fd_sc_hd__conb_1 (output HI, output LO);
    assign HI = 1'b1;
    assign LO = 1'b0;
endmodule
