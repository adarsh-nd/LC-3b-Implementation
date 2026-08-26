module multicore (
    input logic clk,
    input logic reset,
    input logic [15:0] ifetch_data_a,
    input logic [15:0] ifetch_data_b,
    input logic [127:0] mem_rdata,
    input logic mem_ready,
    output logic [15:0] ifetch_addr_a,
    output logic [15:0] ifetch_addr_b,
    output logic mem_request,
    output logic mem_we,
    output logic [15:0] mem_addr,
    output logic [127:0] mem_wdata,
    output logic halted_a,
    output logic halted_b
);

//Core A and Core B Variables
logic request_a, request_b;
logic [1:0] cmd_a, cmd_b;
logic [15:0] addr_a, addr_b;
logic [127:0] wdata_a, wdata_b;
logic [127:0] rdata_a, rdata_b;
logic shared_a, shared_b;
logic done_a, done_b;

//Snoop Variables per Core
logic snoop_hit_a, snoop_hit_b;
logic snoop_m_a, snoop_m_b;
logic [127:0] snoop_wdata_a, snoop_wdata_b;

logic snoop_valid;
logic [1:0] snoop_cmd;
logic [15:0] snoop_addr;
logic snoop_src;

//Core A Instantiation
//tied off here rather than parameterised so both cores share one hardened macro
core c_a(
    .CORE_ID(0),
    .RESET_PC(16'h3000),
    .clk(clk),
    .reset(reset),
    .ifetch_data(ifetch_data_a),   
    .bus_rdata(rdata_a),
    .bus_done(done_a), 
    .bus_shared(shared_a),
    .snoop_valid(snoop_valid),
    .snoop_cmd(snoop_cmd),
    .snoop_addr(snoop_addr),
    .snoop_src(snoop_src),
    .snoop_hit(snoop_hit_a),
    .snoop_m(snoop_m_a),
    .snoop_wdata(snoop_wdata_a),
    .bus_request(request_a),
    .bus_cmd(cmd_a),
    .bus_addr(addr_a),
    .bus_wdata(wdata_a),
    .ifetch_addr(ifetch_addr_a),
    .halted(halted_a)
);

//Core B Instantiation
core c_b(
    .CORE_ID(1),
    .RESET_PC(16'h4000),
    .clk(clk),
    .reset(reset),
    .ifetch_data(ifetch_data_b),   
    .bus_rdata(rdata_b),
    .bus_done(done_b), 
    .bus_shared(shared_b),
    .snoop_valid(snoop_valid),
    .snoop_cmd(snoop_cmd),
    .snoop_addr(snoop_addr),
    .snoop_src(snoop_src),
    .snoop_hit(snoop_hit_b),
    .snoop_m(snoop_m_b),
    .snoop_wdata(snoop_wdata_b),
    .bus_request(request_b),
    .bus_cmd(cmd_b),
    .bus_addr(addr_b),
    .bus_wdata(wdata_b),
    .ifetch_addr(ifetch_addr_b),
    .halted(halted_b)
);

//Copherence Bus Instantiation
coherence_bus coherence(
    .clk(clk),
    .reset(reset),
    .request_a(request_a),
    .cmd_a(cmd_a),
    .addr_a(addr_a),
    .wdata_a(wdata_a),
    .rdata_a(rdata_a),
    .shared_a(shared_a),
    .done_a(done_a),
    .grant_a(),
    .request_b(request_b),
    .cmd_b(cmd_b),
    .addr_b(addr_b),
    .wdata_b(wdata_b),
    .rdata_b(rdata_b),
    .shared_b(shared_b),
    .done_b(done_b),
    .grant_b(),
    .snoop_hit_a(snoop_hit_a),
    .snoop_m_a(snoop_m_a),
    .snoop_wdata_a(snoop_wdata_a),
    .snoop_hit_b(snoop_hit_b),
    .snoop_m_b(snoop_m_b),
    .snoop_wdata_b(snoop_wdata_b),
    .snoop_valid(snoop_valid),
    .snoop_cmd(snoop_cmd),
    .snoop_addr(snoop_addr),
    .snoop_src(snoop_src),
    .mem_request(mem_request),
    .mem_we(mem_we),
    .mem_addr(mem_addr),
    .mem_wdata(mem_wdata),
    .mem_rdata(mem_rdata),
    .mem_ready(mem_ready)
);

endmodule

