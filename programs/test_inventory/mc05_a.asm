; row 5, core A -- read the shared line, then release core B via the flag.
.ORIG x3000
LEA R0, X
LEA R1, FLAG
LDW R2, R0, #0
AND R3, R3, #0
ADD R3, R3, #1
STW R3, R1, #0
HALT
.ORIG x3100
X .FILL x1234
.ORIG x3110
FLAG .FILL x0000
.END
