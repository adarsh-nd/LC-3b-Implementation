module alu(
    input logic [15:0] A,
    input logic [15:0] B,
    input logic [1:0] op,
    output logic [15:0] result,
    output logic [2:0] CC
);

always_comb begin
    //case depending on the operation
    case(op) 
        2'b00: result = A + B;
        2'b01: result = A & B;
        2'b10: result = A ^ B;
        default: result = A;
    endcase

    //CC bits set
    if(result == 0) 
        CC = 3'b010;
    else if(result[15] == 0)
        CC = 3'b001;
    else
        CC = 3'b100;
end

endmodule