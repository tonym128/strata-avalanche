.segment "HEADER"
  .byte "NES", $1A, 2, 1, $01, $00
.segment "ZEROPAGE"
nmis: .res 1
src:  .res 2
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
  ; palettes: pal p slot s = index p*4+s
  lda #$3F
  sta $2006
  lda #0
  sta $2006
  ldx #0
: lda cidx,x
  sta $2007
  inx
  cpx #16
  bne :-
  ; nametable: write 960 bytes from nt via ZP pointer
  lda #$20
  sta $2006
  lda #0
  sta $2006
  lda #<nt
  sta src
  lda #>nt
  sta src+1
  ldx #0            ; page counter 0..3 (4 pages = 1024, nt is 960; extra reads at.bin)
: ldy #0
: lda (src),y
  sta $2007
  iny
  bne :-
  inc src+1
  inx
  cpx #4
  bne :-
  ; attribute table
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
cidx: .byte $0F,$00,$10,$30, $01,$11,$21,$06, $16,$26,$09,$19, $29,$27,$2A,$20
nt: .incbin "nt.bin"
at: .incbin "at.bin"
.segment "VECTORS"
  .word nmi, reset, irq
.segment "CHARS"
  .incbin "chr.bin"