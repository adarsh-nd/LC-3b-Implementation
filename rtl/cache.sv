module cache (
    input logic clk,
    input logic reset,
    input logic request,
    input logic we,
    input logic [15:0] addr,
    input logic size,
    input logic [15:0] wdata,
    input logic [127:0] mem_rdata,
    input logic mem_ready,
    output logic [15:0] rdata,
    output logic stall,
    output logic mem_request,
    output logic mem_we,
    output logic [15:0] mem_addr,
    output logic [127:0] mem_wdata
);

logic [127:0] data [0:1][0:3];
logic [9:0] tag [0:1][0:3];
logic dirty [0:1][0:3];
logic valid [0:1][0:3];
logic [3:0] lru;
logic [1:0] hit;

logic [9:0] addr_tag;
logic [1:0] addr_index;
logic [2:0] addr_word_sel;
logic [3:0] addr_byte_off;

logic hit_any, hit_way, victim_way, victim_v, victim_d, write, 
    allocate, lru_update;
logic [31:0] miss_count, completed_count;

always_comb begin
    addr_tag = addr[15:6];
    addr_index = addr[5:4];
    addr_word_sel = addr[3:1];
    addr_byte_off = addr[3:0];
    
    hit[0] = valid[0][addr_index] && (tag[0][addr_index] == addr_tag);
    hit[1] = valid[1][addr_index] && (tag[1][addr_index] == addr_tag);
    hit_any = hit[1] | hit[0];
    hit_way = hit[1]; //patern matched not arbitrary

    if(valid[0][addr_index] == 0)
        victim_way = 0;
    else if(valid[1][addr_index] == 0)
        victim_way = 1;
    else
        victim_way = lru[addr_index];
    victim_v = valid[victim_way][addr_index];
    victim_d = dirty[victim_way][addr_index];

    rdata = data[hit_way][addr_index][addr_word_sel*16 +: 16];

    if(!mem_we) 
        mem_addr = {addr[15:4], 4'b0000};
    else
        mem_addr = {tag[victim_way][addr_index], addr_index, 4'b0000};
    mem_wdata = data[victim_way][addr_index];
end

cache_control ctrl(
    .clk(clk),
    .reset(reset),
    .request(request),
    .hit(hit_any),
    .victim_v(victim_v),
    .victim_d(victim_d),
    .mem_ready(mem_ready),
    .we(we),
    .stall(stall),
    .mem_request(mem_request),
    .mem_we(mem_we),
    .write(write),
    .allocate(allocate),
    .lru_update(lru_update)
);

always_ff @(posedge clk) begin
    if(reset) begin
        for(int i = 0; i < 2; i++) begin
            for(int j = 0; j < 4; j++) begin
                valid[i][j] <= 0;
            end
        end
        miss_count <= 0;
        completed_count <= 0;
    end
    else begin
        if(write) begin
            if(size)
                data[hit_way][addr_index][addr_word_sel*16 +: 16] <= wdata;
            else
                data[hit_way][addr_index][addr_byte_off*8 +: 8] <= wdata[7:0];
            dirty[hit_way][addr_index] <= 1;
        end
    
        if(allocate) begin
            data[victim_way][addr_index] <= mem_rdata;
            tag[victim_way][addr_index] <= addr_tag;
            valid[victim_way][addr_index] <= 1;
            dirty[victim_way][addr_index] <= 0;
            miss_count <= miss_count + 1;
        end

        if(lru_update) begin
            lru[addr_index] <= ~hit_way;
            completed_count <= completed_count + 1;
        end
    end
end

endmodule
