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
        ; build palette table in $0500: standard NTSC for entries 0-3
        ; $3F00=0F, $3F01=16, $3F02=1A, $3F03=12
        lda #$0F
        sta $0500
        lda #$16
        sta $0501
        lda #$1A
        sta $0502
        lda #$12
        sta $0503
        ; DMA to $3F00
        lda #$05
        sta $4014
forever:
        jmp forever

nmi:
        rti

        .segment "VECTORS"
        .addr nmi
        .addr reset
        .addr nmi
