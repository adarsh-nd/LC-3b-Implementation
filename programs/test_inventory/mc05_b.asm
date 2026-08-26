; row 5, core B -- wait until core A has read the line, then write it.
; Core A must end up invalidated, with no flush: its copy was clean.
.ORIG x4000
LEA R0, PTRS
LDW R1, R0, #0
LDW R2, R0, #1
SPIN LDW R3, R2, #0
     BRz SPIN
AND R4, R4, #0
ADD R4, R4, #7
STW R4, R1, #0
HALT
.ORIG x4120
PTRS .FILL x3100
.FILL x3110
.END
