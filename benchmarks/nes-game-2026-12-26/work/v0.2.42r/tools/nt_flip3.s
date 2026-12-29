.segment "HEADER"
  .byte "NES", $1A, 2, 1, 0, 0
.segment "ZEROPAGE"
frame: .res 1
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
  ; palettes: pal0 reds, pal1 greens, pal2 blues, pal3 yellows
  lda #$3F
  sta $2006
  lda #$00
  sta $2006
  lda #$0F
  sta $2007
  lda #$16
  sta $2007
  lda #$27
  sta $2007
  lda #$30
  sta $2007
  lda #$0F
  sta $2007
  lda #$19
  sta $2007
  lda #$29
  sta $2007
  lda #$3A
  sta $2007
  lda #$0F
  sta $2007
  lda #$12
  sta $2007
  lda #$21
  sta $2007
  lda #$30
  sta $2007
  lda #$0F
  sta $2007
  lda #$16
  sta $2007
  lda #$27
  sta $2007
  lda #$36
  sta $2007
  ; NT0 = tile 1, attrs0 = pal1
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
  lda #$23
  sta $2006
  lda #$C0
  sta $2006
  ldx #64
: lda #$55
  sta $2007
  dex
  bne :-
  ; NT1 = tile 2, attrs1 = pal2
  lda #$24
  sta $2006
  lda #$00
  sta $2006
  ldy #3
: ldx #0
: lda #2
  sta $2007
  inx
  bne :-
  dey
  bne :-
  ldx #192
: lda #2
  sta $2007
  dex
  bne :-
  lda #$27
  sta $2006
  lda #$C0
  sta $2006
  ldx #64
: lda #$AA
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
main:
  lda frame
: cmp frame
  beq :-
  inc frame
  lda frame
  lsr a
  lsr a
  lsr a
  lsr a
  lsr a
  and #1
  ora #$08
  sta $2000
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
