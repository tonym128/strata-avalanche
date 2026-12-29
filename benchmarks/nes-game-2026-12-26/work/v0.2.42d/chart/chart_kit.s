.segment "HEADER"
  .byte "NES", $1A, 2, 1, $01, $00
.segment "ZEROPAGE"
nmis: .res 1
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
  ; palettes (only pal0 matters here)
  lda #$3F
  sta $2006
  lda #0
  sta $2006
  ldx #0
: lda pal,x
  sta $2007
  inx
  cpx #16
  bne :-
  ; nametable: write 4 pages (1024 bytes) from nt
  lda #$20
  sta $2006
  lda #0
  sta $2006
  ldy #4
: ldx #0
: lda nt,x
  sta $2007
  inx
  bne :-
  dey
  bne :-
  ; attribute table at $23C0 (64 bytes)
  lda #$23
  sta $2006
  lda #$C0
  sta $2006
  ldx #0
: lda at,x
  sta $2007
  inx
  cpx #64
  bne :-
  lda #0
  sta $2005
  sta $2005
  lda #%10001000
  sta $2000
  lda #%00011110
  sta $2001
forever:
  jmp forever
nmi:
  pha
  lda #0
  sta $2003
  inc nmis
  pla
  rti
irq:
  rti
.segment "RODATA"
pal: .byte $0F,$00,$10,$30, $0F,$0F,$0F,$0F, $0F,$0F,$0F,$0F, $0F,$0F,$0F,$0F
nt: .incbin "nt.bin"
at: .incbin "at.bin"
.segment "VECTORS"
  .word nmi, reset, irq
.segment "CHARS"
  .incbin "kitchr.bin"