; row 7, core B -- races core A for the same line straight out of reset.
.ORIG x4000
LEA R0, PTRS
LDW R1, R0, #0
LDW R2, R1, #0
HALT
.ORIG x4120
PTRS .FILL x3100
.END
