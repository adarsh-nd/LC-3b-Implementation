; test38 - byte store must preserve the other byte of the word; load-of-zero CC
.ORIG x3000
LEA R0, W             ; R0 = x3016
AND R1, R1, #0
ADD R1, R1, #-1       ; R1 = 0xFFFF
STB R1, R0, #0        ; low byte  -> MEM[x3016] = 0xAAFF (high byte kept)
LDW R2, R0, #0        ; R2 = 0xAAFF  CC=N
LDB R3, R0, #1        ; R3 = 0xFFAA  CC=N
AND R4, R4, #0
STB R4, R0, #1        ; high byte -> MEM[x3016] = 0x00FF (low byte kept)
LDW R5, R0, #0        ; R5 = 0x00FF  CC=P
LDW R6, R0, #1        ; R6 = 0x0000  CC=Z  (load of zero sets Z)
HALT
W .FILL xAA55
.FILL x0000
.END
