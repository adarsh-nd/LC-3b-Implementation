; test36 - shift edge cases: amount 0, amount 15, arithmetic vs logical right
.ORIG x3000
AND R0, R0, #0
ADD R0, R0, #-1       ; R0 = 0xFFFF
LSHF  R1, R0, #0      ; R1 = 0xFFFF  CC=N  (shift by zero is identity)
RSHFL R2, R0, #15     ; R2 = 0x0001  CC=P
RSHFA R3, R0, #15     ; R3 = 0xFFFF  CC=N  (sign replicated)
LSHF  R4, R0, #15     ; R4 = 0x8000  CC=N
AND R5, R5, #0
ADD R5, R5, #1
LSHF  R5, R5, #14     ; R5 = 0x4000  CC=P  (same reg as src and dst)
RSHFA R6, R5, #14     ; R6 = 0x0001  CC=P  (positive: no sign fill)
RSHFL R7, R0, #8      ; R7 = 0x00FF  CC=P
HALT
.END
