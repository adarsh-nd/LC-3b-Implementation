; test30 - ALU reg-reg and reg-imm ops, sign extension, wraparound, CC
.ORIG x3000
AND R0, R0, #0        ; R0 = 0x0000  CC=Z
ADD R1, R0, #15       ; R1 = 0x000F  CC=P   (max positive imm5)
ADD R2, R0, #-16      ; R2 = 0xFFF0  CC=N   (min negative imm5)
ADD R3, R1, R2        ; R3 = 0xFFFF  CC=N   (reg-reg, crosses zero)
AND R4, R1, R2        ; R4 = 0x0000  CC=Z
XOR R5, R1, R2        ; R5 = 0xFFFF  CC=N
NOT R6, R5            ; R6 = 0x0000  CC=Z
ADD R7, R6, #-1       ; R7 = 0xFFFF  CC=N   (0 - 1 wraps)
HALT
.END
