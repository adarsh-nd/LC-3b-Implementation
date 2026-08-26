; row 6, core A -- read the line, wait for core B to read it too, then write.
; With both caches holding it shared, the write must issue an upgrade.
.ORIG x3000
LEA R0, X
LEA R1, FLAG
LDW R2, R0, #0
SPIN LDW R3, R1, #0
     BRz SPIN
AND R4, R4, #0
ADD R4, R4, #9
STW R4, R0, #0
HALT
.ORIG x3100
X .FILL x1234
.ORIG x3110
FLAG .FILL x0000
.END
