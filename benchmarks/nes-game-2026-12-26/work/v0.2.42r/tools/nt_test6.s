.segment "HEADER"
  .byte "NES", $1A, 2, 1, 0, 0
.segment "CODE"
reset:
  sei
  cld
  ldx #$40
  stx $4017
  ldx #$FF
  txs
  inx
  stx $2000
  stx $2001
: bit $2002
  bpl :-
  txa
: sta $00,x
  sta $0100,x
  sta $0200,x
  sta $0300,x
  sta $0400,x
  sta $0500,x
  sta $0600,x
  sta $0700,x
  inx
  bne :-
  ; palettes
  lda #$3F
  sta $2006
  lda #$00
  sta $2006
  lda #$0F
  sta $2007
  lda #$21
  sta $2007
  lda #$30
  sta $2007
  lda #$0F
  sta $2007
  lda #$0F
  sta $2007
  lda #$11
  sta $2007
  lda #$21
  sta $2007
  lda #$30
  sta $2007
  lda #$0F
  sta $2007
  lda #$16
  sta $2007
  sta $2007
  lda #$26
  sta $2007
  lda #$36
  sta $2007
  lda #$0F
  sta $2007
  lda #$09
  sta $2007
  lda #$19
  sta $2007
  lda #$29
  sta $2007
  ; NT0: column c = tile (c mod 4); attributes all pal1
  lda #$20
  sta $2006
  lda #$00
  sta $2006
  ldy #30
: ldx #0
: txa
  and #3
  sta $2007
  inx
  cpx #32
  bne :-
  dey
  bne :-
  lda #$23
  sta $2006
  lda #$C0
  sta $2006
  ldx #64
: lda #$55
  sta $2007
  dex
  bne :-
  lda #$88
  sta $2000
  lda #%00011110
  sta $2001
main:
  jmp main
nmi:
  pha
  lda #0
  sta $2003
  lda #$02
  sta $4014
  pla
  rti
.segment "VECTORS"
  .word nmi
  .word reset
  .word reset
.segment "CHARS"
  .incbin "test.chr"
