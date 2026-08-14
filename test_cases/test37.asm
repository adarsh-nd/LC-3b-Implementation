; test37 - reverse-copy a block: interleaved loads and stores, ascending and
;          descending pointers, source must survive intact
.ORIG x3000
LEA R0, SRC           ; R0 = x3018
LEA R1, DST           ; R1 = x3020
AND R2, R2, #0
ADD R2, R2, #4        ; count
ADD R1, R1, #6        ; R1 = x3026, last DST word
CLOOP LDW R3, R0, #0
      STW R3, R1, #0
      ADD R0, R0, #2
      ADD R1, R1, #-2
      ADD R2, R2, #-1
      BRp CLOOP
HALT
SRC .FILL x1111
.FILL x2222
.FILL x3333
.FILL x4444
DST .FILL x0000
.FILL x0000
.FILL x0000
.FILL x0000
.END
