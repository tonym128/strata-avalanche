.segment "HEADER"
  .byte "NES", $1A, 2, 1, $01, $00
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
  ; palette: all four palettes: c0=$30(white) c1=$0F c2=$0F c3=$0F
  lda #$3F
  sta $2006
  lda #$00
  sta $2006
  ldx #0
: lda #0
  cpx #4
  bne :+
  lda #$30
: sta $2007
  inx
  cpx #32
  bne :-
  ; clear name tables to tile 1 (black-ish? tile1=green) -> use tile 0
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
  lda #%10001000
  sta $2000
  lda #%00011110
  sta $2001
loop:
  jmp loop
nmi:
  rti
.segment "VECTORS"
  .word nmi, reset, irq
.segment "CHARS"
  .incbin "tchr.bin"
irq: rti
