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
  ldx $2002
  lda #$3F
  sta $2006
  lda #$00
  sta $2006
  lda #$0F
  sta $2007
  lda #$2A
  sta $2007
  lda #$10
  sta $2007
  lda #$30
  sta $2007
  ; repeat for palettes 1-3
  lda #$0F
  sta $2007
  lda #$2A
  sta $2007
  lda #$10
  sta $2007
  lda #$30
  sta $2007
  lda #$0F
  sta $2007
  lda #$2A
  sta $2007
  lda #$10
  sta $2007
  lda #$30
  sta $2007
  lda #$0F
  sta $2007
  lda #$2A
  sta $2007
  lda #$10
  sta $2007
  lda #$30
  sta $2007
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
irq:
  rti
.segment "VECTORS"
  .word nmi, reset, irq
.segment "CHARS"
  .incbin "tchr.bin"
