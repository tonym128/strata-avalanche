; attribute probe 2: all-white then all-blue then all-green attrs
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
        ; palettes: 0=red 1=green 2=blue 3=white
        lda #$0F
        sta $3F00
        lda #$16
        sta $3F01
        lda #$1A
        sta $3F05
        lda #$12
        sta $3F09
        lda #$30
        sta $3F0D
        ; fill NT0 nametable (960 writes) with tile 1
        lda #$20
        sta $2006
        lda #$00
        sta $2006
        ldx #$00
:       lda #$01
        sta $2007
        inx
        bne :-
forever:
        inc $0010
        lda $0010
        cmp #60
        bcc w3
        cmp #120
        bcc w2
        jmp w1
w3:     ; attrs = 3 (white)
        lda #$23
        sta $2006
        lda #$C0
        sta $2006
        ldx #$00
:       lda #$03
        sta $2007
        inx
        bne :-
        jmp forever
w2:     ; attrs = 2 (blue)
        lda #$23
        sta $2006
        lda #$C0
        sta $2006
        ldx #$00
:       lda #$02
        sta $2007
        inx
        bne :-
        jmp forever
w1:     ; attrs = 1 (green)
        lda #$23
        sta $2006
        lda #$C0
        sta $2006
        ldx #$00
:       lda #$01
        sta $2007
        inx
        bne :-
        jmp forever

nmi:
        rti

        .segment "VECTORS"
        .addr nmi
        .addr reset
        .addr nmi