; VRAM readback test: fill NT with a known pattern, read it back, compare.
; $0200 = 0 if all match, else 1. $0201 = first mismatch VRAM addr low byte.
        .export _start

        .segment "CODE"
_start:
        sei
        cld
        ldx #$FF
        txs
        lda #$00
: sta $0000,x
  sta $0100,x
  sta $0200,x
  inx
  bne :-
        lda #$00
        sta $2000
        sta $2001
        ; write NT: row r col c -> id = (r*4 + c//8) & 255
        lda #$20
        sta $2006
        lda #$00
        sta $2006
        ldx #$00
:       txa
        lsr a
        lsr a
        lsr a
        lsr a               ; r = x/32
        tay
        tya
        asl a
        asl a               ; r*4
        clc
        txa
        and #$1F
        lsr a
        lsr a
        lsr a               ; c//8
        adc r0
        ...
