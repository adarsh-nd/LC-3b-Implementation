module fetch(
    input  logic [15:0] PC,
    output logic [15:0] ifetch_addr,
    input  logic [15:0] ifetch_data,
    output logic [15:0] instruction
);

assign ifetch_addr = PC;
assign instruction = ifetch_data;

endmodule
