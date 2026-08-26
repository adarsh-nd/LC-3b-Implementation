; mc02 core A -- the producer.
; Writes a payload, then sets a flag. Order matters: the flag is the signal
; that the payload is ready, so it must be written second.
; Payload and flag live on different lines AND in different cache sets, so
; neither one riding along with the other can make this test pass.
.ORIG x3000
LEA R0, PAYLOAD       ; x3100, set 0
LEA R1, FLAG          ; x3110, set 1
AND R2, R2, #0
ADD R2, R2, #-1       ; R2 = xFFFF, distinctive enough not to occur by accident
STW R2, R0, #0
AND R3, R3, #0
ADD R3, R3, #1
STW R3, R1, #0
HALT
.ORIG x3100
PAYLOAD .FILL x0000
.ORIG x3110
FLAG .FILL x0000
.END
