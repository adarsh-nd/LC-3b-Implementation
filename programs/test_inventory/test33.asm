; test33 - counted loop with backward branch, pointer walk, signed accumulate
.ORIG x3000
LEA R0, ARR           ; R0 = x3016  data pointer
AND R1, R1, #0        ; R1 = sum
AND R2, R2, #0
ADD R2, R2, #5        ; R2 = count
LOOP BRz DONE
     LDW R3, R0, #0
     ADD R1, R1, R3
     ADD R0, R0, #2
     ADD R2, R2, #-1
     BR LOOP
DONE HALT
ARR .FILL #1
.FILL #2
.FILL #3
.FILL xFFF6           ; -10
.FILL #4
.END
