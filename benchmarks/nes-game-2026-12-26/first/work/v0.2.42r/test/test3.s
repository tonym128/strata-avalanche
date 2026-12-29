; probe 3: nametable pattern (tx+ty)&3 with tiles 1,2,3 / attrs all 0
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
        ; palettes: 0=(black,red,green,blue) 1=(black,white,yellow,cyan)
        lda #$0F
        sta $3F00
        lda #$16
        sta $3F01
        lda #$1A
        sta $3F02
        lda #$12
        sta $3F03
        lda #$0F
        sta $3F04
        lda #$30
        sta $3F05
        lda #$28
        sta $3F06
        lda #$27
        sta $3F07
        ; fill NT0: 960 tiles, tile = (ty*32+tx)&3  (0,1,2,3 cycling)
        lda #$20
        sta $2006
        lda #$00
        sta $2006
        ldy #$00
:       ldx #$00
:       txa
        and #$03
        sta $2007
        inx
        bne :-
        iny
        cpy #$04
        bne :-
        ; attrs all 0
        lda #$23
        sta $2006
        lda #$C0
        sta $2006
        ldx #$00
:       lda #$00
        sta $2007
        inx
        bne :-
        lda #$1E
        sta $2001
forever:
        jmp forever

nmi:
        rti

        .segment "VECTORS"
        .addr nmi
        .addr reset
        .addr nmi