; test42 - LRU replacement picks the right victim. Touch A, then B, then A
;          again. That makes B the least recently used, so bringing in C must
;          evict B and leave A resident. The final load of A then hits.
;          A broken LRU evicts A instead and that last load misses, which the
;          hit/miss counters detect.
.ORIG x3000
LEA R0, A             ; x3100
LEA R1, B             ; x3140
LEA R2, C             ; x3180
LDW R3, R0, #0        ; miss -> way 0 = A
LDW R4, R1, #0        ; miss -> way 1 = B
LDW R5, R0, #0        ; HIT on A -> B becomes least recently used
LDW R6, R2, #0        ; miss -> must evict B, not A
LDW R7, R0, #0        ; HIT -> only true if A survived
HALT
.ORIG x3100
A .FILL x1111
.ORIG x3140
B .FILL x2222
.ORIG x3180
C .FILL x3333
.END
