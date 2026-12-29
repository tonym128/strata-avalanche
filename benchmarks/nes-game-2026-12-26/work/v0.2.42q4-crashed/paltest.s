; palette calibration: NT0 blocks show palette entries of $3F00-0F, NT1 of $3F10-1F
.segment "HEADER"
  .byte "NES", $1A, 2, 1, $01, $00
.segment "ZEROPAGE"
nmis: .res 1
t1:   .res 1
t2:   .res 1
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
  ; palettes: $3Fn = n
  lda #$3F
  sta $2006
  lda #$00
  sta $2006
  ldx #0
: txa
  sta $2007
  inx
  cpx #32
  bne :-
  ; NT0 nametable: 16 blocks (2x2 tiles) in row 0
  lda #$20
  sta $2006
  lda #$00
  sta $2006
  ldy #0
:
: tya
  and #3
  sta t1
  tya
  asl a
  sta t2
  lda t1
  sta $2007
  sta $2007
  sta $2007
  sta $2007
  iny
  cpy #16
  bne :-
  ; NT0 attributes: byte b covers blocks 2b,2b+1 -> pal = b/2 in both quadrants
  lda #$23
  sta $2006
  lda #$C0
  sta $2006
  ldy #0
:
: tya
  lsr a
  lsr a
  sta t1
  asl a
  asl a
  clc
  adc t1
  sta $2007
  iny
  cpy #8
  bne :-
  ; NT1 nametable
  lda #$24
  sta $2006
  lda #$00
  sta $2006
  ldy #0
:
: tya
  and #3
  sta t1
  tya
  asl a
  sta t2
  lda t1
  sta $2007
  sta $2007
  sta $2007
  sta $2007
  iny
  cpy #16
  bne :-
  ; NT1 attributes
  lda #$27
  sta $2006
  lda #$C0
  sta $2006
  ldy #0
:
: tya
  lsr a
  lsr a
  sta t1
  asl a
  asl a
  clc
  adc t1
  sta $2007
  iny
  cpy #8
  bne :-
  lda #$02
  sta $2005
  sta $2005
  lda #%10001000
  sta $2000
  lda #%00011110
  sta $2001
main:
  lda nmis
: cmp nmis
  beq :-
  jmp main
nmi:
  inc nmis
  rti
irq:
  rti
.segment "VECTORS"
  .word nmi, reset, irq
.segment "CHARS"
  .incbin "chr.bin"