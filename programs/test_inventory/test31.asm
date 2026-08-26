; test31 - LDW / LDB addressing, byte lanes, sign extension, load CC
.ORIG x3000
LEA R0, DATA          ; R0 = x3010
LDW R1, R0, #0        ; R1 = 0x8001  CC=N
LDW R2, R0, #1        ; R2 = 0x7FFF  CC=P   (offset6 is word-scaled)
LDB R3, R0, #0        ; R3 = 0x0001  CC=P   (low byte of x8001)
LDB R4, R0, #1        ; R4 = 0xFF80  CC=N   (high byte, sign extended)
LDB R5, R0, #2        ; R5 = 0xFFFF  CC=N   (low byte of x7FFF)
LDB R6, R0, #3        ; R6 = 0x007F  CC=P   (high byte of x7FFF)
HALT
DATA .FILL x8001
.FILL x7FFF
.END
