module coherence_bus (
    input logic clk,
    input logic reset,
    input logic request_a,
    input logic [1:0] cmd_a,
    input logic [15:0] addr_a,
    input logic [127:0] wdata_a,
    input logic request_b,
    input logic [1:0] cmd_b,
    input logic [15:0] addr_b,
    input logic [127:0] wdata_b,
    input logic snoop_hit_a,
    input logic snoop_m_a,
    input logic [127:0] snoop_wdata_a,
    input logic snoop_hit_b,
    input logic snoop_m_b,
    input logic [127:0] snoop_wdata_b,
    input logic [127:0] mem_rdata,
    input logic mem_ready,
    output logic grant_a,
    output logic [127:0] rdata_a,
    output logic shared_a,
    output logic done_a,
    output logic grant_b,
    output logic [127:0] rdata_b,
    output logic shared_b,
    output logic done_b,
    output logic snoop_valid,
    output logic [1:0] snoop_cmd,
    output logic [15:0] snoop_addr,
    output logic snoop_src,
    output logic mem_request,
    output logic mem_we,
    output logic [15:0] mem_addr,
    output logic [127:0] mem_wdata
);

logic [1:0] cmd_reg;
logic [15:0] addr_reg;
logic [127:0] wdata_reg;
logic winner_reg;
logic shared_reg;
logic [127:0] flush_data_reg;
logic [1:0] current_state, next_state;

//Bus SIgnal and Snooping Bus States
localparam IDLE = 2'b00, SNOOP = 2'b01, FLUSH = 2'b10, ACCESS = 2'b11;
localparam BUS_RD = 2'b00, BUS_RDX = 2'b01, BUS_UPGRADE = 2'b10, BUS_WB = 2'b11;

logic any_req;
logic winner;
logic other_hit;
logic other_m;
logic [127:0] other_wdata;
logic done_pulse;
logic [1:0] cmd;

logic [31:0] counter [0:3];

always_comb begin   
    //Adjudicates core requests
    any_req = request_a | request_b;
    if(request_a)
        winner = 0;
    else
        winner = 1;
    
    //Sets other based on the core that sends the request
    if(winner_reg) begin
        other_hit = snoop_hit_a;
        other_m = snoop_m_a;
        other_wdata = snoop_wdata_a;
    end
    else begin
        other_hit = snoop_hit_b;
        other_m = snoop_m_b;
        other_wdata = snoop_wdata_b;
    end

    next_state = current_state;
    mem_request = 0;
    mem_we = 0;
    mem_addr = 0;
    mem_wdata = 0;
    cmd = 2'b00;

    //Snoop Bus Transition FSM
    case(current_state)
        IDLE: begin
            if(any_req) begin
                if(winner) begin
                    cmd = cmd_b;
                end
                else begin
                    cmd = cmd_a;
                end

                if(cmd == BUS_WB) //writeback goes straight to memory, nothing to snoop
                    next_state = ACCESS;
                else
                    next_state = SNOOP;
            end
        end
        SNOOP: begin
            if(cmd_reg == BUS_UPGRADE) //permission only, never touches memory
                next_state = IDLE;
            else if(other_m)
                next_state = FLUSH;
            else
                next_state = ACCESS;
        end
        FLUSH: begin
            mem_request = 1;
            mem_we = 1;
            mem_addr = addr_reg;
            mem_wdata = flush_data_reg;
            if(mem_ready)
                next_state = ACCESS;            
        end
        ACCESS: begin
            mem_request = 1;
            mem_we = (cmd_reg == BUS_WB);
            mem_addr = addr_reg;
            mem_wdata = wdata_reg;
            if(mem_ready)
                next_state = IDLE;
        end 
        default: begin
            mem_request = 0;
            mem_we = 0;
        end
    endcase

    //Snoop and Core Update
    snoop_valid = (current_state == SNOOP);
    snoop_cmd = cmd_reg;
    snoop_addr = addr_reg;
    snoop_src = winner_reg;
    done_pulse = ((current_state == ACCESS) && mem_ready) | ((current_state == SNOOP) && (cmd_reg == BUS_UPGRADE));
    done_a = done_pulse && (winner_reg == 0);
    grant_a = ((current_state != IDLE) && (winner_reg == 0));
    done_b = done_pulse && (winner_reg == 1);
    grant_b = ((current_state != IDLE) && (winner_reg == 1));
    rdata_a = mem_rdata;
    shared_a = shared_reg;
    rdata_b = mem_rdata;
    shared_b = shared_reg;
end

always_ff @(posedge clk) begin
    if(reset) begin
        current_state <= IDLE;
        winner_reg <= 0;
        for(int i = 0; i < 4; i++) begin //Counter Reset
            counter[i] = 0;
        end
    end
    else begin
        current_state <= next_state;
        //State Update
        if(current_state == IDLE) begin
            if(any_req) begin
                if(winner) begin
                    cmd_reg <= cmd_b;
                    addr_reg <= addr_b;
                    wdata_reg <= wdata_b;
                end
                else begin
                    cmd_reg <= cmd_a;
                    addr_reg <= addr_a;
                    wdata_reg <= wdata_a;
                end
                winner_reg <= winner;
                counter[cmd] <= counter[cmd] + 1;
            end
        end

        //Snoop State Behavior
        if(current_state == SNOOP) begin
            shared_reg <= other_hit;
            flush_data_reg <= other_wdata;
        end
    end
end
endmodule
