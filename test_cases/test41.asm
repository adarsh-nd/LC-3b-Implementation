; test41 - DIRTY eviction. The one test that can detect a wrong writeback
;          address. Store to A, then force A out of the cache with two other
;          same-set lines, then read A back. The value can only be correct if
;          the evicted line was written to A's own address rather than to the
;          address of the line that replaced it.
.ORIG x3000
LEA R0, A             ; x3100
LEA R1, B             ; x3140
LEA R2, C             ; x3180
AND R3, R3, #0
ADD R3, R3, #15       ; R3 = 0x000F
STW R3, R0, #0        ; miss, allocate, then write -> A's line is dirty
LDW R4, R1, #0        ; miss -> fills the other way
LDW R5, R2, #0        ; miss -> evicts A, which is DIRTY: writeback required
LDW R6, R0, #0        ; miss -> re-fetch A from memory; must read back 0x000F
HALT
.ORIG x3100
A .FILL x1111
.ORIG x3140
B .FILL x2222
.ORIG x3180
C .FILL x3333
.END
