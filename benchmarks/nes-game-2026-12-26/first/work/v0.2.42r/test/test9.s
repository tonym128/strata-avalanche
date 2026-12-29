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
        ; palette 0: index1=red, index2=green, index3=blue
        lda #$0F
        sta $3F00
        lda #$16
        sta $3F01
        lda #$1A
        sta $3F02
        lda #$12
        sta $3F03
        ; copy NT0 (960 bytes) from ROM $A000
        lda #$20
        sta $2006
        lda #$00
        sta $2006
        ldx #$00
        ldy #$00
:       lda $A000,x
        sta $2007
        inx
        bne :-
        iny
        cpy #$04
        bne :-
forever:
        jmp forever

nmi:
        rti

        .segment "VECTORS"
        .addr nmi
        .addr reset
        .addr nmi
