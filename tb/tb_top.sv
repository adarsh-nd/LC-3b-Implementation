// Simulation top level: the two-core chip plus off-chip main memory.
// Only `multicore` and what it instantiates is synthesizable; main_memory is
// not. All core-to-bus wiring now lives inside multicore, so this file only
// joins the chip to memory.

module tb_top #(
    parameter LATENCY = 8
)
(
    input logic clk,
    input logic reset
);

logic [15:0] ifetch_addr_a;
logic [15:0] ifetch_data_a;
logic [15:0] ifetch_addr_b;
logic [15:0] ifetch_data_b;

logic halted_a;
logic halted_b;

logic mem_request;
logic mem_we;
logic [15:0] mem_addr;
logic [127:0] mem_wdata;
logic [127:0] mem_rdata;
logic mem_ready;

multicore core (
    .clk(clk),
    .reset(reset),
    .ifetch_addr_a(ifetch_addr_a),
    .ifetch_data_a(ifetch_data_a),
    .ifetch_addr_b(ifetch_addr_b),
    .ifetch_data_b(ifetch_data_b),
    .mem_request(mem_request),
    .mem_we(mem_we),
    .mem_addr(mem_addr),
    .mem_wdata(mem_wdata),
    .mem_rdata(mem_rdata),
    .mem_ready(mem_ready),
    .halted_a(halted_a),
    .halted_b(halted_b)
);

main_memory #(
    .LATENCY(LATENCY)
) mem
(
    .clk(clk),
    .ifetch_addr_a(ifetch_addr_a),
    .ifetch_data_a(ifetch_data_a),
    .ifetch_addr_b(ifetch_addr_b),
    .ifetch_data_b(ifetch_data_b),
    .line_request(mem_request),
    .line_we(mem_we),
    .line_addr(mem_addr),
    .line_wdata(mem_wdata),
    .line_rdata(mem_rdata),
    .line_ready(mem_ready)
);

endmodule
