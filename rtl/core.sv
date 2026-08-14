module core(
    input  logic clk,
    input  logic reset,
    input  logic [15:0] ifetch_data,   
    input logic [127:0] line_rdata,
    input logic line_ready, 
    output logic line_request,
    output logic line_we,
    output logic [15:0] line_addr,
    output logic [127:0] line_wdata,
    output logic [15:0] ifetch_addr,
    output logic halted
);

logic [15:0] PC;
logic [2:0] CC;

logic stall;
logic [15:0] cache_rdata;

logic [15:0] instruction;
fetch f1(
    .PC(PC),
    .ifetch_addr(ifetch_addr),
    .ifetch_data(ifetch_data),
    .instruction(instruction)
);

logic [2:0] sr1;
logic [2:0] sr2;
logic [4:0] imm;
logic steer;
logic [15:0] offset;
logic lshf;
logic [1:0] alu_op;
logic [3:0] opcode;
logic [2:0] dr;
logic [1:0] shf;
logic reg_wr_en;
logic mem_rd_en;
logic mem_wr_en;
logic size;
decode d1(
    .instruction(instruction),
    .sr1(sr1),
    .sr2(sr2),
    .imm(imm),
    .steer(steer),
    .offset(offset),
    .lshf(lshf),
    .alu_op(alu_op),
    .opcode(opcode),
    .dr(dr),
    .shf(shf),
    .reg_wr_en(reg_wr_en),
    .mem_rd_en(mem_rd_en),
    .mem_wr_en(mem_wr_en),
    .size(size)
);

logic [15:0] WrData;
logic [15:0] alu_out;
logic [2:0] CC_in;
logic [2:0] WrAdd_actual;
logic WrEn_actual;

always_comb begin
    if(opcode == 4'b0100) begin
        WrData = PC + 2;
        WrAdd_actual = 3'd7;
        WrEn_actual = 1'b1;
    end else begin
        WrData = mem_rd_en ? RdData : alu_out;
        WrAdd_actual = dr;
        WrEn_actual = reg_wr_en;
    end
end

always_comb begin
    CC_in = new_CC;
    if(mem_rd_en & reg_wr_en) begin
        if(RdData == 0)
            CC_in = 3'b010;
        else if(RdData[15] == 0)
            CC_in = 3'b001;
        else
            CC_in = 3'b100;
    end
end

logic [15:0] RdData1, RdData2, RdData3;
register_file r1(
    .WrEn(WrEn_actual && !stall),
    .WrAdd(WrAdd_actual),
    .WrData(WrData),
    .RdAdd1(sr1),
    .RdAdd2(sr2),
    .clk(clk),
    .RdData1(RdData1),
    .RdData2(RdData2),
    .reset(reset),
    .RdAdd3(dr),
    .RdData3(RdData3)
);

logic [15:0] addr_out;
logic [15:0] new_PC;
logic [2:0] new_CC;
execute e1(
    .rd_data1(RdData1),
    .rd_data2(RdData2),
    .imm(imm),
    .steer(steer),
    .offset(offset),
    .lshf(lshf),
    .alu_op(alu_op),
    .opcode(opcode),
    .dr(dr),
    .shf(shf),
    .PC(PC),
    .clk(clk),
    .CC(CC),
    .jsr_mode(instruction[11]),
    .alu_out(alu_out),
    .addr_out(addr_out),
    .new_PC(new_PC),
    .new_CC(new_CC)
);

cache c1(
    .clk(clk),
    .reset(reset),
    .request(mem_rd_en | mem_wr_en),
    .we(mem_wr_en),
    .addr(addr_out),
    .size(size),
    .wdata(RdData3),
    .rdata(cache_rdata),
    .stall(stall),
    .mem_request(line_request),
    .mem_we(line_we),
    .mem_addr(line_addr),
    .mem_wdata(line_wdata),
    .mem_rdata(line_rdata),
    .mem_ready(line_ready)
);

// Byte lane selection and sign extension on the word main memory returns.
logic [15:0] RdData;
mem_access m1(
    .addr(addr_out),
    .mem_rd_en(mem_rd_en),
    .size(size),
    .mem_word(cache_rdata),
    .rd_data(RdData)
);

always_ff @(posedge clk) begin
    if(reset) begin
        PC <= 16'h3000;
        CC <= 3'b010;
        halted <= 0;
    end
    else if(!halted && !stall) begin
        if (instruction == 16'hF025)
            halted <= 1;
        else begin
            PC <= new_PC;
            CC <= CC_in;
        end
    end
end

endmodule
