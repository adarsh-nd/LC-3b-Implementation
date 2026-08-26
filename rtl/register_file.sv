module register_file(
    input logic WrEn, 
    input logic [2:0] WrAdd, 
    input logic [15:0] WrData, 
    input logic [2:0] RdAdd1, 
    input logic [2:0] RdAdd2, 
    input logic [2:0] RdAdd3,
    input logic clk, 
    input logic reset,
    output logic [15:0] RdData1, RdData2, RdData3
);

logic [15:0] registers [0:7];

assign RdData1 = registers[RdAdd1];
assign RdData2 = registers[RdAdd2];
assign RdData3 = registers[RdAdd3];

//Register Updates
always_ff @(posedge clk) begin
    if(reset)
        for(int i = 0; i < 8; i++)
            registers[i] <= 16'b0;
    else if(WrEn)
        registers[WrAdd] <= WrData;
end

endmodule