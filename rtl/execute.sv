module execute(
        input logic [15:0] rd_data1,     
        input logic [15:0] rd_data2,     
        input logic [4:0] imm,     
        input logic steer,     
        input logic [15:0] offset,      
        input logic lshf,     
        input logic [1:0] alu_op,     
        input logic [3:0] opcode,     
        input logic [2:0] dr,     
        input logic [1:0] shf,
        input logic [15:0] PC,
        input logic clk,
        input logic [2:0] CC,
        input logic jsr_mode,
        output logic [15:0] alu_out,
        output logic [15:0] addr_out,
        output logic [15:0] new_PC,
        output logic [2:0] new_CC
);

logic [15:0] alu_result;
logic [15:0] alu_b;
logic [15:0] addr_result;
logic [15:0] addr_a;
logic [2:0] CC_result;

always_comb begin
    //Steering Bit ALU Behavior
    if(steer)
        alu_b = {{11{imm[4]}}, imm};
    else
        alu_b = rd_data2;

    if((opcode == 4 && jsr_mode) || (opcode == 0) || (opcode == 14))
        addr_a = PC + 2;
    else
        addr_a = rd_data1;
end
//ALU Instantiation
alu alu_inst(
    .A(rd_data1), 
    .B(alu_b), 
    .op(alu_op), 
    .CC(CC_result), 
    .result(alu_result)
);

//Address ALU Instantiation
addr_alu addr_inst(
    .addr1(addr_a), 
    .addr2(offset), 
    .lshf(lshf), 
    .result(addr_result)
);

//CC, PC, and ALU Updates
always_comb begin
    new_CC = CC;
    new_PC = PC + 2;
    alu_out = alu_result;
    addr_out = addr_result;
    case(opcode)
        4'b0000 : begin
            if((dr & CC) != 3'b0)
                new_PC = addr_result;
        end
        4'b0001 : begin 
            new_CC = CC_result; 
        end
        4'b0100 : new_PC = addr_result;
        4'b0101 : new_CC = CC_result; 
        4'b1001 : new_CC = CC_result; 
        4'b1100 : new_PC = addr_result;
        4'b1101 : begin
            if(shf == 2'b00)
                alu_out = (rd_data1 << offset);
            else if(shf == 2'b01)
                alu_out = (rd_data1 >> offset);
            else if(shf == 2'b11)
                alu_out = 16'($signed(rd_data1) >>> offset);


            if(alu_out == 0)
                new_CC = 3'b010;
            else if(alu_out[15] == 0)
                new_CC = 3'b001;
            else
                new_CC = 3'b100;
        end
        4'b1110 : alu_out = addr_result;
        4'b1111 : new_PC = addr_result;
        default: ;
    endcase

end
endmodule

