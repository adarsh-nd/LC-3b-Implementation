module addr_alu(
    input logic [15:0] addr1,
    input logic [15:0] addr2,
    input logic lshf,
    output logic [15:0] result
);

always_comb begin
    //multiplies offset by 2 for word offset instructions
    if(lshf)
        result = addr1 + (addr2 << 1);
    else
        result = addr1 + addr2;
end

endmodule