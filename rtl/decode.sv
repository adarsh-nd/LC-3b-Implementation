module decode(
    input logic [15:0] instruction,
    output logic [2:0] sr1,
    output logic [2:0] sr2,
    output logic [4:0] imm,
    output logic steer,
    output logic [15:0] offset, 
    output logic lshf,
    output logic [1:0] alu_op,
    output logic [3:0] opcode,
    output logic [2:0] dr,
    output logic [1:0] shf,
    output logic reg_wr_en,
    output logic mem_rd_en,
    output logic mem_wr_en,
    output logic size
);

//Bit Assignments
assign sr1 = instruction[8:6];
assign sr2 = instruction[2:0];
assign dr = instruction[11:9];
assign steer = instruction[5];
assign opcode = instruction[15:12];
assign imm = instruction[4:0];
assign shf = instruction[5:4];

//Offsets of differing lengths that depend on the instruction
logic [3:0] off4;
logic [5:0] off6;
logic [7:0] off8;
logic [8:0] off9;
logic [10:0] off11;

assign off4 = instruction[3:0];
assign off6 = instruction[5:0];
assign off8 = instruction[7:0];
assign off9 = instruction[8:0];
assign off11 = instruction[10:0];

always_comb begin
    //Default Values
    alu_op = 2'b11;
    lshf = 0;
    offset = 16'b0;
    size = 0;
    reg_wr_en = 0;
    mem_rd_en = 0;
    mem_wr_en = 0;

    //Opcode Case that determines Instruction Behavior
    case(opcode)
        4'b0000: begin
            offset = {{7{off9[8]}}, off9};
            lshf = 1;                
        end
        4'b0001: begin
            reg_wr_en = 1'b1;
            alu_op = 2'b00;
        end
        4'b0010: begin
            offset = {{10{off6[5]}}, off6};
            reg_wr_en = 1'b1;
            mem_rd_en = 1'b1;
        end
        4'b0011: begin
            mem_wr_en = 1'b1;
            offset = {{10{off6[5]}}, off6};
        end
        4'b0100: begin
            if(instruction[11])
                offset = {{5{off11[10]}}, off11};
            lshf = 1;
        end
        4'b0101: begin
            reg_wr_en = 1'b1;
            alu_op = 2'b01;
        end
        4'b0110: begin
            offset = {{10{off6[5]}}, off6};
            reg_wr_en = 1'b1;
            mem_rd_en = 1'b1;
            size = 1;
            lshf = 1;
        end
        4'b0111: begin
            offset = {{10{off6[5]}}, off6};
            size = 1;
            lshf = 1;
            mem_wr_en = 1;
        end
        4'b1001: begin
            reg_wr_en = 1'b1;
            alu_op = 2'b10;
        end
        4'b1101: begin
            reg_wr_en = 1;
            offset = {{12{1'b0}}, off4};
        end
        4'b1110: begin
            offset = {{7{off9[8]}}, off9};
            reg_wr_en = 1;
            lshf = 1;
        end
        4'b1111: begin
            offset = {{8{1'b0}}, off8};
        end
        default: ;
    endcase
end

endmodule