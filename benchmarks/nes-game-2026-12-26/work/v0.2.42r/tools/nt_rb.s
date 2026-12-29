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
  ; palettes: pal0=red-ish, pal1=green-ish
  lda #$3F
  sta $2006
  lda #$00
  sta $2006
  lda #$0F
  sta $2007
  lda #$16
  sta $2007
  lda #$26
  sta $2007
  lda #$36
  sta $2007
  lda #$0F
  sta $2007
  lda #$19
  sta $2007
  lda #$29
  sta $2007
  lda #$39
  sta $2007
  ; NT0 all tile 1
  lda #$20
  sta $2006
  lda #$00
  sta $2006
  ldy #3
: ldx #0
: lda #1
  sta $2007
  inx
  bne :-
  dey
  bne :-
  ldx #192
: lda #1
  sta $2007
  dex
  bne :-
  ; attrs0 at $23C0 = pal1 (green)
  lda #$23
  sta $2006
  lda #$C0
  sta $2006
  ldx #64
: lda #$55
  sta $2007
  dex
  bne :-
  lda #0
  sta $2005
  sta $2005
  lda #$88
  sta $2000
  lda #%00011110
  sta $2001
  ; read back attrs0 and NT0 first bytes into $0400/$0401
  lda #$23
  sta $2006
  lda #$C0
  sta $2006
  lda $2007
  sta $0400
  lda $2007
  sta $0401
  lda $2007
  sta $0402
  lda $2007
  sta $0403
  lda #$20
  sta $2006
  lda #$00
  sta $2006
  lda $2007
  sta $0404
  lda $2007
  sta $0405
  lda $2007
  sta $0406
  lda $2007
  sta $0407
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
