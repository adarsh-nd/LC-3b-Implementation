// Takes the raw aligned word returned by memory and produces the value the
// instruction actually wants: the whole word for LDW, or the addressed byte
// sign extended to 16 bits for LDB.
module mem_access(
    input  logic [15:0] addr,
    input  logic        mem_rd_en,
    input  logic        size,        // 1 = word, 0 = byte
    input  logic [15:0] mem_word,
    output logic [15:0] rd_data
);

always_comb begin
    if(mem_rd_en) begin
        if(size)
            rd_data = mem_word;
        else if(addr[0])
            rd_data = {{8{mem_word[15]}}, mem_word[15:8]};
        else
            rd_data = {{8{mem_word[7]}}, mem_word[7:0]};
    end
    else
        rd_data = 16'b0;
end

endmodule
