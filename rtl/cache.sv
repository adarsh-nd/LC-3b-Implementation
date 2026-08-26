module cache
(
    input logic CORE_ID,
    input logic clk,
    input logic reset,
    input logic request,
    input logic we,
    input logic [15:0] addr,
    input logic size,
    input logic [15:0] wdata,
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
    output logic [15:0] rdata,
    output logic stall,
    output logic bus_request,
    output logic [1:0] bus_cmd,
    output logic [15:0] bus_addr,
    output logic [127:0] bus_wdata
);

//Set and Way arrays
logic [127:0] data [0:1][0:3];
logic [9:0] tag [0:1][0:3]; 
logic [1:0] state [0:1][0:3];

logic [3:0] lru;
logic [1:0] hit;

//MESI and Bus Signal parameters
//bit 1 is set for E and M only, so it doubles as "writable without the bus"
localparam I = 2'b00, S = 2'b01, E = 2'b10, M = 2'b11;
localparam BUS_RD = 2'b00, BUS_RDX = 2'b01, BUS_UPGRADE = 2'b10, BUS_WB = 2'b11;

//Cache Address Split
logic [9:0] addr_tag;
logic [1:0] addr_index;
logic [2:0] addr_word_sel;
logic [3:0] addr_byte_off;

//Snoop data
logic [9:0] snoop_tag;
logic [1:0] snoop_index;
logic [1:0] snoop_way_hit;
logic snoop_way;

logic hit_any, hit_way, victim_way, victim_v, victim_d, write, 
    allocate, lru_update;

logic [31:0] miss_count, completed_count;
logic hit_writable;
logic snoop_busy;

always_comb begin
    //Address Split
    addr_tag = addr[15:6];
    addr_index = addr[5:4];
    addr_word_sel = addr[3:1];
    addr_byte_off = addr[3:0];
    
    //Hit Detection
    hit[0] = (state[0][addr_index] != I) && (tag[0][addr_index] == addr_tag);
    hit[1] = (state[1][addr_index] != I) && (tag[1][addr_index] == addr_tag);
    hit_any = hit[1] | hit[0];

    //Hit Variable Logic
    hit_way = hit[1]; //only one way can hit, so hit[1] is already the index
    hit_writable = hit_any & state[hit_way][addr_index][1]; //E or M, safe to write now

    if(state[0][addr_index] == I)
        victim_way = 0;
    else if(state[1][addr_index] == I)
        victim_way = 1;
    else
        victim_way = lru[addr_index];

    //Victim Valid and Dirty Set
    victim_v = (state[victim_way][addr_index] != I);
    victim_d = (state[victim_way][addr_index] == M);

    //Read Data Fetch
    rdata = data[hit_way][addr_index][addr_word_sel*16 +: 16];

    //Bus Address Fetch
    if(bus_cmd != BUS_WB) 
        bus_addr = {addr[15:4], 4'b0000};
    else
        bus_addr = {tag[victim_way][addr_index], addr_index, 4'b0000};
    bus_wdata = data[victim_way][addr_index];

    //Snoop Logic
    snoop_tag = snoop_addr[15:6];
    snoop_index = snoop_addr[5:4];

    snoop_way_hit[0] = (state[0][snoop_index] != I) && (tag[0][snoop_index] == snoop_tag);
    snoop_way_hit[1] = (state[1][snoop_index] != I) && (tag[1][snoop_index] == snoop_tag);
    snoop_way = snoop_way_hit[1]; //same trick as hit_way

    if(snoop_valid) begin
        snoop_hit = snoop_way_hit[1] | snoop_way_hit[0];
        snoop_m = snoop_hit && (state[snoop_way][snoop_index] == M);
        snoop_wdata = data[snoop_way][snoop_index];
    end
    else begin
        snoop_hit = 0;
        snoop_m = 0;
        snoop_wdata = 0;
    end
    snoop_busy = snoop_valid & (snoop_src != CORE_ID) & snoop_hit; //someone else is snooping our line, hold off
end

//Cache Control Instantiation
cache_control ctrl(
    .clk(clk),
    .reset(reset),
    .request(request),
    .hit(hit_any),
    .victim_v(victim_v),
    .victim_d(victim_d),
    .bus_done(bus_done),
    .we(we),
    .stall(stall),
    .bus_request(bus_request),
    .bus_cmd(bus_cmd),
    .write(write),
    .allocate(allocate),
    .lru_update(lru_update),
    .hit_writable(hit_writable),
    .snoop_busy(snoop_busy)
);

always_ff @(posedge clk) begin
    if(reset) begin
        for(int i = 0; i < 2; i++) begin
            for(int j = 0; j < 4; j++) begin
                state[i][j] <= I;
            end
        end
        miss_count <= 0;
        completed_count <= 0;
    end
    else begin
        //Data Write
        if(write) begin
            if(size)
                data[hit_way][addr_index][addr_word_sel*16 +: 16] <= wdata;
            else
                data[hit_way][addr_index][addr_byte_off*8 +: 8] <= wdata[7:0];
            state[hit_way][addr_index] <= M;
        end

        //State Update
        if(allocate) begin
            data[victim_way][addr_index] <= bus_rdata;
            tag[victim_way][addr_index] <= addr_tag;
            if(bus_cmd == BUS_RDX)
                state[victim_way][addr_index] <= M;
            else if(bus_shared)
                state[victim_way][addr_index] <= S;
            else
                state[victim_way][addr_index] <= E;
            miss_count <= miss_count + 1;
        end

        //LRU Update
        if(lru_update) begin
            lru[addr_index] <= ~hit_way; //one bit per set, points at the way we did not just touch
            completed_count <= completed_count + 1;
        end

        if(snoop_valid && (snoop_src != CORE_ID) && snoop_hit) begin
            if(snoop_cmd == BUS_RD)
                state[snoop_way][snoop_index] <= S;
            else
                state[snoop_way][snoop_index] <= I;
        end
    end
end

endmodule
