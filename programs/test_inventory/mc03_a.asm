; row 1 -- core A reads a line nobody else touches. Must land in E.
.ORIG x3000
LEA R0, X
LDW R1, R0, #0
HALT
.ORIG x3100
X .FILL x1234
.END
