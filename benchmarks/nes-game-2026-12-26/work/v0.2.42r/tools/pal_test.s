; Palette calibration v2: name table tiles = col%4 (color idx 0-3),
; attribute block b -> palette b%4; NMI rewrites palettes every 16 frames.
.segment "HEADER"
  .byte "NES", $1A, 2, 1, $01, $00
.segment "ZEROPAGE"
frame: .res 1
mark:  .res 1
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
  sta $0300,x
  sta $0400,x
  sta $0500,x
  sta $0600,x
  sta $0700,x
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
  ldx #0
: lda palA,x
  stx $01
  lda palA,x
  sta $2007
  inx
  cpx #32
  bne :-
  ; name table: tile = col%4
  lda #$20
  sta $2006
  lda #$00
  sta $2006
  ldx #30
rowloop:
  ldy #0
colloop:
  tya
  and #3
  sta $2007
  iny
  cpy #32
  bne colloop
  dex
  bne rowloop
  ; attributes: block b -> palette b%4
  lda #$23
  sta $2006
  lda #$C0
  sta $2006
  ldy #0
attrloop:
  tya
  and #3
  sta $2007
  iny
  tya
  cpy #64
  bne attrloop
  lda #0
  sta $2005
  sta $2005
  lda #%10001000
  sta $2000
  lda #%00011110
  sta $2001
main:
  lda frame
: cmp frame
  beq :-
  jmp main
nmi:
  pha
  inc frame
  lda frame
  and #15
  bne done
  lda frame
  and #31
  cmp #16
  bne done
  lda #$3F
  sta $2006
  lda #$00
  sta $2006
  ldx #0
: lda palB,x
  sta $2007
  inx
  cpx #32
  bne :-
done:
  pla
  rti
irq:
  rti
.segment "RODATA"
palA: .byte $0F,$00,$10,$30, $0F,$01,$11,$21, $0F,$06,$16,$26, $0F,$09,$19,$29
palB: .byte $0F,$0D,$0E,$2D, $0F,$0A,$1A,$2A, $0F,$07,$17,$27, $0F,$02,$12,$22
.segment "VECTORS"
  .word nmi, reset, irq
.segment "CHARS"
  .incbin "pal_test.chr"