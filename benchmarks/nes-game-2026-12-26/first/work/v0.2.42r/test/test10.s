        .segment "CODE"
reset:
        sei
        cld
        ldx #$40
        stx $4017
        ldx #$FF
        txs
        lda #$00
        tax
:       sta $0000,x
        inx
        bne :-
        lda #$00
        tax
:       sta $0200,x
        inx
        bne :-
        lda #$00
        sta $2000
        sta $2001
:       lda $2002
        bpl :-
:       lda $2002
        bpl :-
        ; NT0: tile 1 everywhere
        lda #$20
        sta $2006
        lda #$00
        sta $2006
        ldy #$03
:       ldx #$00
:       lda #$01
        sta $2007
        inx
        bne :-
        dey
        bne :-
        ; scan palette 0 entries 1..3 over frames
        ldx #$01
frame:
        txa
        clc
        adc #$3F
        sta $3F00+1
        ; wait vblank
:       lda $2002
        bpl :-
:       lda $2002
        bpl :-
        inx
        cpx #$04
        bne frame
forever:
        jmp forever

nmi:
        rti

        .segment "VECTORS"
        .addr nmi
        .addr reset
        .addr nmi
