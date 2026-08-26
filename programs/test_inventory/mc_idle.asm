; A core that does nothing. Used as the partner for tests where only one core
; acts, so the other still reaches HALT and the harness can finish.
.ORIG x4000
HALT
.END
