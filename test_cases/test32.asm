; test32 - STW / STB byte lane selection, store-then-load, stores must not set CC
.ORIG x3000
LEA R0, BUF           ; R0 = x3018
AND R1, R1, #0
ADD R1, R1, #-1       ; R1 = 0xFFFF
STW R1, R0, #0        ; MEM[x3018] = 0xFFFF
AND R2, R2, #0
ADD R2, R2, #10       ; R2 = 0x000A
STB R2, R0, #0        ; low  byte -> MEM[x3018] = 0xFF0A
ADD R3, R2, #5        ; R3 = 0x000F
STB R3, R0, #1        ; high byte -> MEM[x3018] = 0x0F0A
LDW R4, R0, #0        ; R4 = 0x0F0A  CC=P
STW R4, R0, #1        ; MEM[x301A] = 0x0F0A   (CC must stay P)
HALT
BUF .FILL x0000
.FILL x0000
.END
