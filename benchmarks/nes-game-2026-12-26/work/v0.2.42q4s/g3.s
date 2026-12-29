; FROSTBOUND - minimal BX3D view viewer (NROM, no banking)
; Shows pre-rendered third-person cave views; D-pad cycles them.
.segment "HEADER"
  .byte "NES", $1A, 2, 1, $01, $00     ; 2 x 16 KB PRG, 1 x 8 KB CHR, vertical mirroring
.segment "ZEROPAGE"
cur:   .res 1          ; currently displayed view index
curNT: .res 1          ; 0 = NT0 shown, 1 = NT1 shown
vreq:  .res 1          ; requested view index
pad:   .res 1
prev:  .res 1
rise:  .res 1
srcptr: .res 2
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
vwait: bit $2002
  bpl vwait
  ; palettes (32 bytes incl. mirrors)
  lda #$3F
  sta $2006
  lda #$00
  sta $2006
  tax
palp: lda palette,x
  sta $2007
  inx
  cpx #32
  bne palp
  ; clear OAM (sprites off-screen)
  lda #$FF
  sta $0200
  ; write title (view 0) to NT0 while rendering is off
  lda #0
  sta cur
  sta curNT
  sta vreq
  jsr load_view
  lda #%10001000                        ; NMI on, kit BG/sprite pattern settings
  sta $2000
  lda #%00011110                        ; rendering on
  sta $2001
  lda #0
  sta prev
main:
  ; wait for vsync (one input pass per frame)
vwait2: bit $2002
  bpl vwait2
  lda #1
  sta $4016
  lda #$00
  sta $4016
  ldx #8
pads: lda $4016
  lsr a
  rol pad
  dex
  bne pads
  ; rising edge = now 1, was 0
  lda prev
  eor #%11111111
  and pad
  sta rise
  ; START (bit 4) from title -> view 1
  lda rise
  and #%00010000
  beq chkright
  lda cur
  bne chkright
  lda #1
  sta vreq
  jsr load_view
  jmp upd
chkright:
  ; RIGHT (bit 0) rising -> next view, cycle 1..8
  lda rise
  and #%00000001
  beq chkleft
  lda cur
  beq upd
  clc
  adc #1
  and #%00000111
  bne wr
  lda #8
wr: sta vreq
  jsr load_view
  jmp upd
chkleft:
  ; LEFT (bit 1) rising -> prev view, cycle 1..8
  lda rise
  and #%00000010
  beq upd
  lda cur
  beq upd
  clc
  adc #7
  and #%00000111
  bne wl
  lda #1
wl: sta vreq
  jsr load_view
upd:
  lda pad
  sta prev
  jmp main
; ---- write view `vreq` to NT0 (rendering off) and show it ----
load_view:
  lda #$00                          ; rendering OFF (safe VRAM writes)
  sta $2001
  clc
  lda #<ntsbase
  sta srcptr
  lda #>ntsbase
  sta srcptr+1
  ldx vreq
vloop: beq sp
  clc
  lda srcptr
  adc #$00
  sta srcptr
  lda srcptr+1
  adc #$04
  sta srcptr+1
  dex
  jmp vloop
sp:
  lda #$20                          ; NT0 tile address
  sta $2006
  lda #$00
  sta $2006
  ldx #0
pg:
  ldy #0
bt:
  lda (srcptr),y
  sta $2007
  iny
  bne bt
  inc srcptr+1
  inx
  cpx #4
  bne pg
  lda #%00011000                    ; rendering ON (BG + sprites, no emphasis)
  sta $2001
  lda vreq
  sta cur
  rts
palette:
  ; $3F00 black bg; grayscale-safe palettes so the cave reads as shaded stone/snow
  ; (no risky hues that could render pink). P0 snow bright, P1/P2 wall shades, P3 accent.
  .byte $00, $0F,$20,$30,$10, $00, $10,$20,$30,$00, $00, $00,$10,$20,$30, $00, $0F,$20,$10,$30
  .byte $00, $0F,$20,$30,$10, $00, $10,$20,$30,$00, $00, $00,$10,$20,$30, $00, $0F,$20,$10,$30
nmi:
  rti
irq:
  rti
.segment "RODATA"
ntsbase:
  .incbin "ntsel.bin"
.segment "VECTORS"
  .word nmi, reset, irq
.segment "CHARS"
  .incbin "chr.bin"