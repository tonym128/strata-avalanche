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
        ; build palette in $0400: 0F 27 16 30 then 0F 16 27 30
        lda #$0F
        sta $0400
        lda #$27
        sta $0401
        lda #$16
        sta $0402
        lda #$30
        sta $0403
        lda #$0F
        sta $0404
        lda #$16
        sta $0405
        lda #$27
        sta $0406
        lda #$30
        sta $0407
        ; DMA $0400 -> $3F00
        lda #$04
        sta $4014
forever:
        jmp forever

nmi:
        rti

        .segment "VECTORS"
        .addr nmi
        .addr reset
        .addr nmi
