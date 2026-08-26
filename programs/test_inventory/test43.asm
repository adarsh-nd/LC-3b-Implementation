; test43 - a byte store must survive eviction intact. STB modifies one byte of
;          a 16-byte line; the writeback has to carry the merged line, not the
;          store data and not the original line. Reading it back after eviction
;          checks the merge, the dirty bit, and the writeback together.
.ORIG x3000
LEA R0, A             ; x3100, holds xF0F0
LEA R1, B             ; x3140
LEA R2, C             ; x3180
AND R3, R3, #0
ADD R3, R3, #5        ; R3 = 0x0005
STB R3, R0, #0        ; low byte only -> A becomes xF005, line goes dirty
LDW R4, R1, #0        ; miss -> fills the other way
LDW R5, R2, #0        ; miss -> evicts A, dirty: writeback required
LDW R6, R0, #0        ; re-fetch A; must be xF005, not xF0F0 and not x0005
HALT
.ORIG x3100
A .FILL xF0F0
.ORIG x3140
B .FILL x2222
.ORIG x3180
C .FILL x3333
.END
