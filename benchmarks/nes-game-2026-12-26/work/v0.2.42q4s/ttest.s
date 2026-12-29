.segment "HEADER"
  .byte "NES", $1A, 2, 1, $01, $00
.segment "ZEROPAGE"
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
  inx
  bne :-
: bit $2002
  bpl :-
  lda #$3F
  sta $2006
  lda #$00
  sta $2006
  tax
: lda palette,x
  sta $2007
  inx
  cpx #32
  bne :-
  lda #$20
  sta $2006
  lda #$00
  sta $2006
  ldy #16
  tax
: lda #0
  sta $2007
  inx
  bne :-
  dey
  bne :-
  ; NT0=tile1(green) NT1=tile2(gray) NT2=tile3(white) NT3=tile4(checker) at $2042/$2442/$2842/$2C42
  lda #$20
  sta $2006
  lda #$42
  sta $2006
  lda #1
  sta $2007
  lda #$24
  sta $2006
  lda #$42
  sta $2006
  lda #2
  sta $2007
  lda #$28
  sta $2006
  lda #$42
  sta $2006
  lda #3
  sta $2007
  lda #$2C
  sta $2006
  lda #$42
  sta $2006
  lda #4
  sta $2007
  lda #0
  sta $2005
  sta $2005
  lda #%10001000
  sta $2000
  lda #%00011110
  sta $2001
loop:
  jmp loop
nmi:
  rti
palette:
  .byte $0F,$2A,$10,$30, $0F,$2A,$10,$30, $0F,$2A,$10,$30, $0F,$2A,$10,$30
.segment "VECTORS"
  .word nmi, reset, irq
.segment "CHARS"
  .incbin "tchr.bin"
irq: rti
