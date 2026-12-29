; PPU bit test v2: kit init sequence + markers in all 4 name tables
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
  stx $4010
: bit $2002
  bpl :-
  txa
: sta $00,x
  sta $0100,x
  sta $0200,x
  sta $0300,x
  inx
  bne :-
  lda #$FF
: sta $0200,x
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
: sta $2007
  inx
  bne :-
  dey
  bne :-
  ; markers: tile1@$2042 tile2@$2442 tile3@$2842 tile4@$2C42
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
  ; sprite 0: tile 1 at (100,100)
  lda #100
  sta $0200
  lda #1
  sta $0201
  lda #0
  sta $0202
  lda #100
  sta $0203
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
  pha
  lda #0
  sta $2003
  lda #$02
  sta $4014
  pla
  rti
palette:
  .byte $0F,$00,$10,$30, $0F,$01,$11,$21, $0F,$06,$16,$26, $0F,$09,$19,$29
  .byte $0F,$16,$27,$30, $0F,$01,$11,$21, $0F,$06,$16,$26, $0F,$09,$19,$29
.segment "VECTORS"
  .word nmi, reset, irq
.segment "CHARS"
  .incbin "chr.bin"
irq: rti