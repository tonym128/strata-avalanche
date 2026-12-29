; attribute layout probe v3
.segment "CODE"
reset:
  sei
  cld
  ldx #$40
  stx $4017
  ldx #$ff
  txs
  lda #$00
  sta $2001
  ; clear VRAM $2000-$27FF (1024 bytes) via 16-bit counter
  lda #$20
  sta $2006
  lda #$00
  sta $2006
  lda #$04
  sta $00
clrv: lda #$00
  sta $2007
  dec $00
  bne clrv
  ; fill nametables $2000-$27FF with tile 1
  lda #$20
  sta $2006
  lda #$00
  sta $2006
  lda #$04
  sta $00
clrn: lda #$01
  sta $2007
  dec $00
  bne clrn
  ; attribute gradient at $23C0: 15 rows x 16 cols, value = (row&3)+1
  lda #$23
  sta $2006
  lda #$c0
  sta $2006
  ldx #$00
attr1:
  ldy #$00
attr2:
  txa
  and #$03
  ora #$01
  sta $2007
  iny
  cpy #$10
  bne attr2
  inx
  cpx #$10
  bne attr1
  ; palettes from table
  lda #$3f
  sta $2006
  lda #$00
  sta $2006
  ldx #$00
pal1: lda paldata,X
  sta $2007
  inx
  cpx #$20
  bne pal1
  lda #$0e
  sta $2001
loop:
  jmp loop

paldata:
  .byte $0f,$30,$16,$12   ; P0: trans, white, red, blue
  .byte $0f,$18,$28,$1c   ; P1: trans, green, yellow, cyan
  .byte $0f,$14,$27,$19   ; P2: trans, purple, orange, ltblue
  .byte $0f,$0d,$16,$01   ; P3: trans, dkgreen, ltred, dkblue

.segment "VECTORS"
  .word $0000
  .word reset
  .word $0000