; mc02 core B -- the consumer.
; Spins on the flag, then reads the payload and records what it saw.
; Core B cannot LEA into core A's region -- x3100 is far outside the range of
; a PC-relative offset from x4000 -- so the addresses are loaded as constants
; from core B's own data instead.
.ORIG x4000
LEA R0, PTRS          ; x4120, set 2
LDW R1, R0, #0        ; payload address
LDW R2, R0, #1        ; flag address
SPIN LDW R3, R2, #0
     BRz SPIN
LDW R4, R1, #0        ; must observe core A's payload, not the initial value
STW R4, R0, #2
HALT
.ORIG x4120
PTRS .FILL x3100
.FILL x3110
.FILL x0000
.END
