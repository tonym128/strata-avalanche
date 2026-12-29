; A complete small NES program (ca65): text on the screen, a sprite moved by the pad. A tested starting point; change or replace it.
.segment "HEADER"
  .byte "NES", $1A, 2, 1, $01, $00     ; 2 x 16 KB PRG, 1 x 8 KB CHR, vertical mirroring, mapper 0
.segment "ZEROPAGE"
nmis:   .res 1                          ; counts frames
pad:    .res 1                          ; A B select start up down left right (bit 7 .. bit 0)
px:     .res 1
py:     .res 1
.segment "CODE"
reset:
  sei
  cld
  ldx #$40
  stx $4017                             ; no APU interrupt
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
  lda #$FF                              ; all sprites below the screen
: sta $0200,x
  inx
  bne :-
: bit $2002
  bpl :-
  lda #$3F                              ; palettes
  sta $2006
  lda #$00
  sta $2006
  tax
: lda palette,x
  sta $2007
  inx
  cpx #32
  bne :-
  lda #$20                              ; clear name table 0 and its attributes: 4 x 256 bytes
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
  lda #$21                              ; text at row 10, column 11
  sta $2006
  lda #$4B
  sta $2006
  ldx #0
: lda text,x
  beq :+
  sta $2007
  inx
  bne :-
: lda #120
  sta px
  sta py
  lda #$20                              ; MARKER tile1 at $2042
  sta $2006
  lda #$42
  sta $2006
  lda #1
  sta $2007
  lda #0
  sta $2005
  sta $2005
  lda #%10001000                        ; NMI on, background tiles at $0000, sprites at $1000
  sta $2000
  lda #%00011110
  sta $2001
main:
  lda nmis
: cmp nmis                              ; once per frame
  beq :-
  lda #1                                ; read the pad
  sta $4016
  sta pad
  lsr a
  sta $4016
: lda $4016
  lsr a
  rol pad
  bcc :-
  lda pad
  lsr a
  bcc :+
  inc px
: lsr a
  bcc :+
  dec px
: lsr a
  bcc :+
  inc py
: lsr a
  bcc :+
  dec py
: lda py                                ; sprite 0: y, tile, attributes, x
  sta $0200
  lda #1
  sta $0201
  lda #0
  sta $0202
  lda px
  sta $0203
  jmp main
nmi:
  pha
  lda #0
  sta $2003
  lda #$02
  sta $4014                             ; copy $0200-$02FF to the sprites
  lda #$20                              ; MARKER tile1 at $2042
  sta $2006
  lda #$42
  sta $2006
  lda #1
  sta $2007
  lda #0
  sta $2005
  sta $2005
  inc nmis
  pla
irq:
  rti
palette:
  .byte $0F,$00,$10,$30, $0F,$01,$11,$21, $0F,$06,$16,$26, $0F,$09,$19,$29
  .byte $0F,$16,$27,$30, $0F,$01,$11,$21, $0F,$06,$16,$26, $0F,$09,$19,$29
text: .byte 1,2,3,0                     ; tile numbers
.segment "VECTORS"
  .word nmi, reset, irq
.segment "CHARS"
  .incbin "chr.bin"
