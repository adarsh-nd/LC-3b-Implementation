; row 3 -- core A reads then writes the same line, alone. The write must be a
; silent E -> M promotion, costing no bus transaction at all.
.ORIG x3000
LEA R0, X
LDW R1, R0, #0
AND R2, R2, #0
ADD R2, R2, #5
STW R2, R0, #0
HALT
.ORIG x3100
X .FILL x1234
.END
