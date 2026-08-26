module core
(
    input logic CORE_ID,
    input logic [15:0] RESET_PC,
    input  logic clk,
    input  logic reset,
    input  logic [15:0] ifetch_data,   
    input logic [127:0] bus_rdata,
    input logic bus_done, 
    input logic bus_shared,
    input logic snoop_valid,
    input logic [1:0] snoop_cmd,
    input logic [15:0] snoop_addr,
    input logic snoop_src,
    output logic snoop_hit,
    output logic snoop_m,
    output logic [127:0] snoop_wdata,
    output logic bus_request,
    output logic [1:0] bus_cmd,
    output logic [15:0] bus_addr,
    output logic [127:0] bus_wdata,
    output logic [15:0] ifetch_addr,
    output logic halted
);

logic [15:0] PC;
logic [2:0] CC;

logic stall;
logic [15:0] cache_rdata;

logic [15:0] instruction;
//Fetch Instantiation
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

//Decode Instantiation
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
    //JSR/JSRR Logic
    if(opcode == 4'b0100) begin
        WrData = PC + 2;
        WrAdd_actual = 3'd7;
        WrEn_actual = 1'b1;
    end else begin
        WrData = mem_rd_en ? RdData : alu_out;
        WrAdd_actual = dr;
        WrEn_actual = reg_wr_en;
    end

    //CC Update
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

//Register File Instantiation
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

//Execute Instantiation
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

//Cache Instantiation
cache c1 
(
    .CORE_ID(CORE_ID),
    .clk(clk),
    .reset(reset),
    .request(mem_rd_en | mem_wr_en),
    .we(mem_wr_en),
    .addr(addr_out),
    .size(size),
    .wdata(RdData3),
    .rdata(cache_rdata),
    .stall(stall),
    .bus_request(bus_request),
    .bus_cmd(bus_cmd),
    .bus_addr(bus_addr),
    .bus_wdata(bus_wdata),
    .bus_rdata(bus_rdata),
    .bus_done(bus_done),
    .bus_shared(bus_shared),
    .snoop_valid(snoop_valid),
    .snoop_cmd(snoop_cmd),
    .snoop_addr(snoop_addr),
    .snoop_src(snoop_src),
    .snoop_hit(snoop_hit),
    .snoop_m(snoop_m),
    .snoop_wdata(snoop_wdata)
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
        PC <= RESET_PC;
        CC <= 3'b010;
        halted <= 0;
    end
    //stall freezes every architectural update, so a cache miss cannot retire an instruction
    else if(!halted && !stall) begin
        if (instruction == 16'hF025) //TRAP x25, the only trap vector implemented
            halted <= 1;
        else begin
            PC <= new_PC;
            CC <= CC_in;
        end
    end
end

endmodule
