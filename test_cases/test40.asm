; test40 - clean eviction. A, B, C are 64 bytes apart so all three map to
;          set 0. Loading all three forces the 2-way set to evict, and the
;          fourth access re-fetches an evicted line. No stores, so every
;          victim is clean and the writeback path must NOT be taken.
.ORIG x3000
LEA R0, A             ; x3100
LEA R1, B             ; x3140
LEA R2, C             ; x3180
LDW R3, R0, #0        ; miss -> fills way 0
LDW R4, R1, #0        ; miss -> fills way 1
LDW R5, R2, #0        ; miss -> evicts the LRU way, clean
LDW R6, R0, #0        ; miss -> A was evicted, re-fetch it
HALT
.ORIG x3100
A .FILL xAAAA
.ORIG x3140
B .FILL xBBBB
.ORIG x3180
C .FILL xCCCC
.END
