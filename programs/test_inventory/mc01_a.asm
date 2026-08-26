; mc01 core A -- sums two words and stores the result, all in its own region.
; Disjoint from core B: different lines, different tags, no sharing at all.
.ORIG x3000
LEA R0, A
LDW R1, R0, #0
LDW R2, R0, #1
ADD R3, R1, R2
STW R3, R0, #2
HALT
.ORIG x3100
A .FILL x0011
.FILL x0022
.FILL x0000
.END
