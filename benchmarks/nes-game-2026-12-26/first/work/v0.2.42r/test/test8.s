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
        ; NT0: tile 0 everywhere (all index 0)
        lda #$20
        sta $2006
        lda #$00
        sta $2006
        ldy #$03
:       ldx #$00
:       lda #$00
        sta $2007
        inx
        bne :-
        dey
        bne :-
        ldx #$00
frame:
        txa
        sta $3F00
:       lda $2002
        bpl :-
:       lda $2002
        bpl :-
        inx
        bne frame
forever:
        jmp forever

nmi:
        rti

        .segment "VECTORS"
        .addr nmi
        .addr reset
        .addr nmi
