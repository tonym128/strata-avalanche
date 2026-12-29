; FROSTBOUND - stage 1: title screen + state loop.
; $F0 frame counter (every NMI), $F1 state: 0 title, 1 play.
.segment "HEADER"
  .byte "NES", $1A, 2, 1, $01, $00     ; 2 x 16 KB PRG, 1 x 8 KB CHR, vertical mirroring, mapper 0

nmis    = $F0                          ; frame counter, read by the checks
state   = $F1                          ; 0 title, 1 play, 2 game over, 3 stage clear

.segment "ZEROPAGE"
pad:     .res 1                        ; A B select start up down left right (bit 7 .. bit 0)
ppuctrl: .res 1                        ; shadow of $2000

.segment "CODE"
reset:
  sei
  cld
  ldx #$40
  stx $4017                            ; no APU interrupt
  ldx #$FF
  txs
  inx
  stx $2000
  stx $2001
  stx $4010
: bit $2002
  bpl :-
  txa                                  ; clear $0000-$07FF (includes zero page)
: sta $00,x
  sta $0100,x
  sta $0300,x
  sta $0400,x
  sta $0500,x
  sta $0600,x
  sta $0700,x
  inx
  bne :-
  lda #$FF                             ; all sprites off screen
: sta $0200,x
  inx
  bne :-
: bit $2002
  bpl :-

  ; palettes: 0 title colours, 1 play colours, 2/3 copies so the sprite mirrors match
  lda #$3F
  sta $2006
  lda #$00
  sta $2006
  ldx #0
: lda palette,x
  sta $2007
  inx
  cpx #32
  bne :-

  ; title screen -> name table 0 ($2000): 30*32 name bytes + 64 attribute bytes
  lda #$20
  sta $2006
  lda #$00
  sta $2006
  ldx #0
  ldy #4
: lda title_sc,x
  sta $2007
  inx
  bne :-
  dey
  bne :-

  ; play screen -> name table 1 ($2400)
  lda #$24
  sta $2006
  lda #$00
  sta $2006
  ldx #0
  ldy #4
: lda play_sc,x
  sta $2007
  inx
  bne :-
  dey
  bne :-

  lda #%00001000                       ; NMI on, name table 0 ($2000), BG at $0000, sprites at $0000
  sta ppuctrl
  sta $2000
  lda #%00011110                       ; display on, BG + sprites
  sta $2001

main:
  lda nmis
: cmp nmis                             ; wait for the next frame
  beq :-
  jmp main

nmi:
  pha
  ; read the pad: strobe, then 8 reads. pad bit0=A bit1=B bit2=select bit3=start
  ; bit4=up bit5=down bit6=left bit7=right
  lda #$01
  sta $4016
  lda #$00
  sta $4016
  ldx #8
: lda $4016
  lsr a
  ror pad
  dex
  bne :-
  inc nmis                             ; frame counter runs in every state
  lda state
  bne done
  lda pad
  and #%00001000                       ; START pressed on the title screen?
  bne go
done:
  pla
  rti
go:
  lda #1
  sta state
  lda ppuctrl
  ora #%10001000                       ; switch to name table 1 (the play picture), keep NMI on
  sta ppuctrl
  sta $2000
  jmp done

irq:
  rti

palette:                               ; palettes 0 and 1, then copies for 2 and 3
  .byte $0F,$12,$2C,$30                ; title: black, dark blue, pale blue, white
  .byte $0F,$11,$2C,$30                ; play:  black, grey,     pale blue, white
  .byte $0F,$12,$2C,$30
  .byte $0F,$11,$2C,$30

.segment "RODATA"
title_sc: .incbin "title_sc.bin"      ; 960 name bytes + 64 attribute bytes
play_sc:  .incbin "play_sc.bin"

.segment "VECTORS"
  .word nmi, reset, irq
.segment "CHARS"
  .incbin "chr.bin"