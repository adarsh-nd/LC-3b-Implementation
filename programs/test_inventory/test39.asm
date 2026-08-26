; test39 - write a strided block then read it all back and sum it.
;          Two full passes over the same 8-word region: the write-then-read
;          pattern a data cache has to get right.
.ORIG x3000
LEA R0, BASE          ; R0 = x3028
AND R1, R1, #0
ADD R1, R1, #8        ; count
AND R2, R2, #0        ; running value
AND R3, R3, #0
WLOOP ADD R2, R2, #3
      STW R2, R0, #0
      ADD R0, R0, #2
      ADD R1, R1, #-1
      BRp WLOOP
LEA R4, BASE          ; second pass over the same addresses
AND R5, R5, #0        ; sum
AND R1, R1, #0
ADD R1, R1, #8
RLOOP LDW R6, R4, #0
      ADD R5, R5, R6
      ADD R4, R4, #2
      ADD R1, R1, #-1
      BRp RLOOP
HALT
BASE .FILL x0000
.FILL x0000
.FILL x0000
.FILL x0000
.FILL x0000
.FILL x0000
.FILL x0000
.FILL x0000
.END
