module cache_control(
    input logic clk, 
    input logic reset,
    input logic request,
    input logic hit,
    input logic victim_v,
    input logic victim_d,
    input logic bus_done,
    input logic we,
    input logic hit_writable,
    input logic snoop_busy,
    output logic stall,
    output logic bus_request,
    output logic [1:0] bus_cmd,
    output logic write,
    output logic allocate,
    output logic lru_update
);

//parameters for the FSM and Bus Signals
localparam IDLE = 2'b00, WB = 2'b01, ALLOCATE = 2'b10, UPGRADE = 2'b11;
localparam BUS_RD = 2'b00, BUS_RDX = 2'b01, BUS_UPGRADE = 2'b10, BUS_WB = 2'b11;

logic needs_upgrade; //used for S->M
logic [1:0] current_state, next_state; 


always_ff @(posedge clk) begin
    if(reset)
        current_state <= IDLE;
    else
        current_state <= next_state;
end

always_comb begin
    next_state = current_state;
    //default instantiations
    stall = 1;
    bus_request = 1;
    bus_cmd = 2'b00;
    write = 0;
    allocate = 0;
    lru_update = 0;

    needs_upgrade = request & hit & we & ~hit_writable; //if it is a write hit, then it requires an upgrade to M

    //Cache Control FSM 
    case(current_state)
        IDLE: begin            
            if((request & ~hit) | needs_upgrade) begin
                if(needs_upgrade)
                    next_state = UPGRADE;
                else if(victim_d && victim_v)
                    next_state = WB;
                else
                    next_state = ALLOCATE;
            end
            stall = (request & ~hit) | needs_upgrade | snoop_busy;
            bus_request = 0;
            write = request & hit & we & hit_writable & ~snoop_busy;
            lru_update = request & hit & ~needs_upgrade; 
        end
        WB: begin
            if(bus_done)
                next_state = ALLOCATE;
            bus_cmd = BUS_WB;
        end
        ALLOCATE: begin
            if(bus_done)
                next_state = IDLE;
            allocate = bus_done;
            if(we)
                bus_cmd = BUS_RDX;
            else
                bus_cmd = BUS_RD;
        end
        UPGRADE: begin
            bus_cmd = BUS_UPGRADE;
            if(bus_done)
                next_state = IDLE;
            stall = ~bus_done;
            write = bus_done;
            lru_update = bus_done;
        end
        default: next_state = IDLE;
    endcase
end
endmodule
