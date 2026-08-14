; test35 - branches that must NOT be taken (fall-through) for every CC state
.ORIG x3000
AND R0, R0, #0        ; CC=Z
ADD R1, R0, #0        ; R1 = 0, CC=Z
BRn  F1               ; not taken
BRp  F1               ; not taken
BRnp F1               ; not taken
ADD R2, R0, #1        ; R2 = 1, CC=P
BRn  F1               ; not taken
BRz  F1               ; not taken
BRnz F1               ; not taken
ADD R3, R0, #-1       ; R3 = 0xFFFF, CC=N
BRz  F1               ; not taken
BRp  F1               ; not taken
BRzp F1               ; not taken
ADD R4, R0, #7        ; R4 = 7 -> success marker, CC=P
HALT
F1   AND R4, R4, #0    ; failure path leaves R4 = 0xFFFF
     ADD R4, R4, #-1
     HALT
.END
