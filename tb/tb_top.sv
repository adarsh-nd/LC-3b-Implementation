// Simulation top level: CPU plus off-chip main memory.
// Only `core` and what it instantiates is synthesizable; main_memory is not.

module tb_top #(
    parameter LATENCY = 8
)
(
    input logic clk,
    input logic reset
);

logic [15:0] ifetch_addr;
logic [15:0] ifetch_data;
logic halted;
logic [127:0] line_rdata;
logic line_ready;
logic line_request;
logic line_we;
logic [15:0] line_addr;
logic [127:0] line_wdata;

core cpu (
    .clk(clk),
    .reset(reset),
    .halted(halted),
    .ifetch_addr(ifetch_addr),
    .ifetch_data(ifetch_data),
    .line_request(line_request),
    .line_we(line_we),
    .line_addr(line_addr),
    .line_wdata(line_wdata),
    .line_rdata(line_rdata),
    .line_ready(line_ready)
);

main_memory #(
    .LATENCY(LATENCY)
) mem 
(
    .clk(clk),
    .ifetch_addr(ifetch_addr),
    .ifetch_data(ifetch_data),
    .line_request(line_request),
    .line_we(line_we),
    .line_addr(line_addr),
    .line_wdata(line_wdata),
    .line_rdata(line_rdata),
    .line_ready(line_ready)
);

endmodule
