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
        ; NT0: tile 0 everywhere, attrs all 0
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
        ; palette 0: ALL entries bright red
        lda #$26
        sta $3F00
        sta $3F01
        sta $3F02
        sta $3F03
forever:
        jmp forever

nmi:
        rti

        .segment "VECTORS"
        .addr nmi
        .addr reset
        .addr nmi
