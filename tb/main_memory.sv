module main_memory #(
    parameter INIT_FILE = "program.hex",
    parameter LATENCY = 8
) 
(
    input logic clk,
    input logic [15:0] ifetch_addr,
    input logic line_request,
    input logic line_we,
    input logic [15:0] line_addr,
    input logic [127:0] line_wdata,
    output logic [127:0] line_rdata,
    output logic line_ready,
    output logic [15:0] ifetch_data
);

logic [7:0] MEMORY [0:32767][0:1];
logic busy;
logic [31:0] countdown;

logic [15:0] temp_mem [0:32767];
initial begin
    $readmemh(INIT_FILE, temp_mem);
    for (int i = 0; i < 32768; i++) begin
        MEMORY[i][0] = temp_mem[i][7:0];
        MEMORY[i][1] = temp_mem[i][15:8];
    end
    busy = 0;
end

assign ifetch_data = {MEMORY[ifetch_addr[15:1]][1], MEMORY[ifetch_addr[15:1]][0]};
assign line_ready = busy && (countdown == 0);

always_ff @(posedge clk) begin
    if(~busy && line_request) begin
        countdown <= LATENCY - 1;
        busy <= 1;
    end
    else if(busy && (countdown != 0)) 
        countdown <= countdown - 1;
    else
        busy <= 0;

    if(line_ready && line_we) begin
        for(int i = 0; i < 8; i++) begin
            {MEMORY[15'(line_addr[15:1]+i)][1],MEMORY[15'(line_addr[15:1]+i)][0]} <= line_wdata[i*16 +: 16];
        end
    end
end

always_comb begin
    for(int i = 0; i <8; i++) begin
        line_rdata[i*16 +: 16] = {MEMORY[15'(line_addr[15:1]+i)][1],MEMORY[15'(line_addr[15:1]+i)][0]};
    end
end

endmodule
