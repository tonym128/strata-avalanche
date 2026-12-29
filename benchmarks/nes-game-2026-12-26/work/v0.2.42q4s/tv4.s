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
  ; fixed delay ~ 30000 cycles
  ldy #117
: dey
  bne :-
  ; palette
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
  ; clear NTs to tile 0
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
  ; marker NT2 $2842 = tile 3 (white)
  lda #$28
  sta $2006
  lda #$42
  sta $2006
  lda #3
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
