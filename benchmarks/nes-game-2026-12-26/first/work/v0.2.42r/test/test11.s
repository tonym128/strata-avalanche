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
        ; set flag
        lda #$01
        sta $0050
forever:
        jmp forever

nmi:
        ; wait for vblank clear
        lda $0050
        beq done
        ; write palette 0: index1=red(16), index2=green(26), index3=blue(12)
        lda #$0F
        sta $3F00
        lda #$16
        sta $3F01
        lda #$1A
        sta $3F02
        lda #$12
        sta $3F03
        lda #$00
        sta $0050
done:
        rti

        .segment "VECTORS"
        .addr nmi
        .addr reset
        .addr nmi
