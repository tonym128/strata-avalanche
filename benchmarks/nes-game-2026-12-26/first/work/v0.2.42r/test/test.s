; attribute layout probe
PRG_OFF = $8000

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
        ; palettes: 0=red 1=green 2=blue 3=white at index 1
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
        ; fill NT0 with tile 1
        lda #$20
        sta $2006
        lda #$00
        sta $2006
        ldx #$00
:       lda #$01
        sta $2007
        inx
        bne :-
        lda #$1E
        sta $2001
forever:
        inc $0010
        lda $0010
        cmp #60
        bcc patA
        cmp #120
        bcc patB
        jmp patC
patA:   ; attr[i] = (i/8)&3  -> bands of 8 attr bytes
        lda #$23
        sta $2006
        lda #$C0
        sta $2006
        ldx #$00
:       txa
        lsr A
        lsr A
        lsr A
        and #$03
        sta $2007
        inx
        bne :-
        jmp forever
patB:   ; attr[i] = i&3  -> fine checker
        lda #$23
        sta $2006
        lda #$C0
        sta $2006
        ldx #$00
:       txa
        and #$03
        sta $2007
        inx
        bne :-
        jmp forever
patC:   ; attr[i] = ((i/8)+(i%8))&3
        lda #$23
        sta $2006
        lda #$C0
        sta $2006
        ldx #$00
:       txa
        lsr A
        lsr A
        lsr A
        sta $0020
        txa
        and #$07
        adc $0020
        and #$03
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