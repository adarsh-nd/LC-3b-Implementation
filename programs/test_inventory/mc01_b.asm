; mc01 core B -- same shape, different data, different region.
.ORIG x4000
LEA R0, B
LDW R1, R0, #0
LDW R2, R0, #1
ADD R3, R1, R2
STW R3, R0, #2
HALT
.ORIG x4100
B .FILL x0044
.FILL x0055
.FILL x0000
.END
