; row 6, core B -- read the shared line, then signal core A that it has.
.ORIG x4000
LEA R0, PTRS
LDW R1, R0, #0
LDW R2, R0, #1
LDW R3, R1, #0
AND R4, R4, #0
ADD R4, R4, #1
STW R4, R2, #0
HALT
.ORIG x4120
PTRS .FILL x3100
.FILL x3110
.END
