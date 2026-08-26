; test34 - nested subroutines: JSR / JSRR / RET linkage through R7
.ORIG x3000
AND R0, R0, #0        ; 3000
LEA R4, SUB2          ; 3002  R4 = x3016
JSR SUB1              ; 3004  R7 = x3006
ADD R1, R0, #0        ; 3006  R1 = R0 after both subroutines
HALT                  ; 3008
SUB1 ADD R0, R0, #5   ; 300A  R0 = 5
     ADD R5, R7, #0   ; 300C  R5 = x3006 (save outer link)
     JSRR R4          ; 300E  R7 = x3010, jump to SUB2
     ADD R0, R0, #3   ; 3010  R0 = 10
     ADD R7, R5, #0   ; 3012  restore outer link
     RET              ; 3014  -> x3006
SUB2 ADD R0, R0, #2   ; 3016  R0 = 7
     ADD R6, R7, #0   ; 3018  R6 = x3010 (inner link)
     RET              ; 301A  -> x3010
.END
