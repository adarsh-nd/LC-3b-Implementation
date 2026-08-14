module cache_control(
    input logic clk, 
    input logic reset,
    input logic request,
    input logic hit,
    input logic victim_v,
    input logic victim_d,
    input logic mem_ready,
    input logic we,
    output logic stall,
    output logic mem_request,
    output logic mem_we,
    output logic write,
    output logic allocate,
    output logic lru_update
);

logic [1:0] current_state, next_state;
localparam IDLE = 2'b00, WB = 2'b01, ALLOCATE = 2'b10;

always_ff @(posedge clk) begin
    if(reset)
        current_state <= IDLE;
    else
        current_state <= next_state;
end

always_comb begin
    next_state = current_state;
    stall = 1;
    mem_request = 1;
    mem_we = 0;
    write = 0;
    allocate = 0;
    lru_update = 0;
    case(current_state)
        IDLE: begin            
            if(request) begin
                if(!hit) begin
                    if(victim_d && victim_v)
                        next_state = WB;
                    else
                        next_state = ALLOCATE;
                end
            end
            stall = request & ~hit;
            mem_request = 0;
            write = request & hit & we;
            lru_update = request & hit; 
        end
        WB: begin
            if(mem_ready)
                next_state = ALLOCATE;
            mem_we = 1;
        end
        ALLOCATE: begin
            if(mem_ready)
                next_state = IDLE;
            allocate = mem_ready;
        end
        default: next_state = IDLE;
    endcase
end
endmodule
