.segment "HEADER"
  .byte "NES", $1A, 2, 1, $01, $00
.segment "ZEROPAGE"
pad: .res 1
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
  tax
: lda pal,x
  sta $2007
  inx
  cpx #32
  bne :-
  lda #$20
  sta $2006
  lda #$00
  sta $2006
  ldx #0
  ldy #4
: lda nt,x
  sta $2007
  inx
  bne :-
  dey
  bne :-
  lda #%10000000
  sta $2000
  lda #%00011110
  sta $2001
main:
  lda $F0
: cmp $F0
  beq :-
  jmp main
nmi:
  inc $F0
  rti
irq:
  rti
pal: .byte $0F,$10,$20,$30, $0F,$10,$20,$30, $0F,$10,$20,$30, $0F,$10,$20,$30
.segment "RODATA"
nt: .incbin "nt.bin"
.segment "VECTORS"
  .word nmi, reset, irq
.segment "CHARS"
  .incbin "chr.bin"
