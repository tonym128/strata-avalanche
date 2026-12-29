.segment "HEADER"
  .byte "NES", $1A, 2, 1, $00, $00     ; NROM: 32KB PRG, 8KB CHR, horizontal mirroring

.segment "ZEROPAGE"
nmis:   .res 1
pad:    .res 1
px:     .res 1
py:     .res 1
dir:    .res 1
state:  .res 1
health: .res 1
stepf:  .res 1
vtarg:  .res 1      ; view target ($FF = none)
voff:   .res 1      ; packed bytes written
ntvis:  .res 1
tmp:    .res 1
tmp2:   .res 1
tmp3:   .res 1
gcell:  .res 1
gofhi:  .res 1
gofflo: .res 1
clr_done: .res 1
hasgate: .res 1

.segment "CODE"
; font tiles
FA = 16
FC = 17
FE = 18
FF = 19
FG = 20
FH = 21
FK = 22
FL = 23
FM = 24
FO = 25
FP = 26
FR = 27
FS = 28
FT = 29
FU = 30
FV = 31
F0 = 32
F1 = 33
F2 = 34
FSP = 35
; sprite OAM tiles (in $0000 bank, 8x16 mode)
SH0 = 48
SH1 = 50
SBAT = 52
SWOLF = 54
SMED = 56
SDOOR = 58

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
  ; palettes
  lda #$3F
  sta $2006
  lda #$00
  sta $2006
  ldx #0
: lda pal,x
  sta $2007
  inx
  cpx #32
  bne :-
  ; clear nametable 0 + attrs
  lda #$20
  sta $2006
  lda #$00
  sta $2006
  ldy #4
  tax
: sta $2007
  inx
  bne :-
  dey
  bne :-
  ; clear nametable 1
  lda #$24
  sta $2006
  lda #$00
  sta $2006
  ldy #4
  tax
: sta $2007
  inx
  bne :-
  dey
  bne :-
  ; init state
  lda #0
  sta state
  sta ntvis
  sta clr_done
  sta hasgate
  lda #$FF
  sta vtarg
  jsr draw_title
  lda #0
  sta $2005
  sta $2005
  lda #%10001000    ; 8x8 sprites, BG pattern table (known-good)
  sta $2000
  lda #%00011110
  sta $2001

main:
  lda nmis
: cmp nmis
  beq :-
  ; read pad
  lda #1
  sta $4016
  sta pad
  lsr a
  sta $4016
: lda $4016
  lsr a
  rol pad
  bcc :-
  lda state
  cmp #0
  bne d1
  jmp title
d1: cmp #1
  bne d3
  jmp play
d3: cmp #3
  bne d5
  jmp clear
d5: jmp main

clear:
  ; draw STAGE CLEAR once, wait for start
  lda clr_done
  bne clr_wait
  lda state
  cmp #3
  bne clr_wait      ; only draw when stage actually cleared
  lda #1
  sta clr_done
  ldx #0
clr_b0:
  lda #$21
  sta $2006
  lda clr_addr0,x
  sta $2006
  ldy #0
clr_w0:
  lda clrmsg,y
  beq clr_d0
  sta $2007
  iny
  bne clr_w0
clr_d0:
  ldx #1
clr_b1:
  lda #$25
  sta $2006
  lda clr_addr1,x
  sta $2006
  ldy #0
clr_w1:
  lda clrmsg,y
  beq clr_wait
  sta $2007
  iny
  bne clr_w1
clr_wait:
  lda pad
  and #$10
  bne clr_restart
  jmp main
clr_restart:
  ; restart
  lda #0
  sta clr_done
  lda #0
  sta state
  jmp main

title:
  lda pad
  and #$10             ; start = bit4
  bne t_go
  jmp main
t_go:
  ; start game
  lda #1
  sta state
  lda #1
  sta px
  lda #1
  sta py
  lda #0
  sta dir
  lda #8
  sta health
  lda #0
  sta stepf
  sta hasgate
  jsr loadview
  jmp main

play:
  lda stepf
  bne pb_busy
  lda pad
  and #$03             ; left|right
  bne pb_turn
  lda pad
  and #$08             ; up
  bne pb_fwd
  lda pad
  and #$04             ; down
  bne pb_back
  jmp pb_done
pb_turn:
  lda pad
  and #$01             ; right?
  bne pb_tr
  lda dir
  sec
  sbc #1
  and #$03
  sta dir
  jsr loadview
  jmp pb_done
pb_tr:
  lda dir
  clc
  adc #1
  and #$03
  sta dir
  jsr loadview
pb_done:
  jmp pb_upd
pb_fwd:
  jsr moveforward
  jmp pb_upd
pb_back:
  jsr movebackward
  jmp pb_upd
pb_busy:
  dec stepf
  jmp pb_upd
pb_upd:
  ; heroine sprite (sprite 0)
  lda #$C8
  sta $0200
  lda #SH0
  sta $0201
  lda #$00
  sta $0202
  lda #$78
  sta $0203
  jmp main

; ---- move forward one cell ----
moveforward:
  ldx dir
  lda ddx,x
  clc
  adc px
  sta tmp
  ldx dir
  lda ddy,x
  clc
  adc py
  sta tmp2
  jmp mvdowell
movebackward:
  lda dir
  eor #2
  tax
  lda ddx,x
  clc
  adc px
  sta tmp
  lda ddy,x
  clc
  adc py
  sta tmp2
mvdowell:
  ; index = tmp2*12 + tmp
  lda tmp2
  asl a
  asl a
  asl a
  sta tmp3
  lda tmp2
  asl a
  asl a
  clc
  adc tmp3
  adc tmp
  clc
  adc #<cells
  sta $FA
  lda #>cells
  adc #0
  sta $FB
  ldy #0
  lda ($FA),y
  jsr chkwalk
  bcs mvd_done
  lda tmp
  sta px
  lda tmp2
  sta py
  lda #8
  sta stepf
  jsr loadview
  jsr checkexit
  jsr checkswitch
mvd_done:
  rts

chkwalk:
  cmp #0
  beq ckw_no
  cmp #7
  beq ckw_no
  cmp #6
  bne ckw_ok
  lda hasgate
  beq ckw_no      ; gate closed until switch flipped
ckw_ok:
  clc
  rts
ckw_no:
  sec
  rts

checkswitch:
  lda py
  asl a
  asl a
  asl a
  sta tmp3
  lda py
  asl a
  asl a
  clc
  adc tmp3
  adc px
  clc
  adc #<cells
  sta $FA
  lda #>cells
  adc #0
  sta $FB
  ldy #0
  lda ($FA),y
  cmp #3
  bne cs_done
  lda #1
  sta hasgate
cs_done:
  rts

checkexit:
  lda py
  asl a
  asl a
  asl a
  sta tmp3
  lda py
  asl a
  asl a
  clc
  adc tmp3
  adc px
  clc
  adc #<cells
  sta $FA
  lda #>cells
  adc #0
  sta $FB
  ldy #0
  lda ($FA),y
  cmp #8
  bne cex_done
  lda #3
  sta state
cex_done:
  rts

draw_title:
  ; clear rows 11 and 15 (text area) to spaces first
  lda #$21
  sta $2006
  lda #$60
  sta $2006
  ldx #32
dt_c1:
  lda #35
  sta $2007
  dex
  bne dt_c1
  ; row 15 ($21E0-$21FF)
  lda #$21
  sta $2006
  lda #$E0
  sta $2006
  ldx #32
dt_c2:
  lda #35
  sta $2007
  dex
  bne dt_c2
  ; now write FROSTCAVE at $216C
  lda #$21
  sta $2006
  lda #$6C
  sta $2006
  ldx #0
dt1:
  lda title1,x
  beq dt2
  sta $2007
  inx
  bne dt1
dt2:
  lda #$21
  sta $2006
  lda #$EA
  sta $2006
  ldx #0
dt3:
  lda title2,x
  beq dt4
  sta $2007
  inx
  bne dt3
dt4:
  rts

; ---- load view for current px,py,dir ----
loadview:
  ; compute view index from lookup
  lda py
  asl a
  asl a
  asl a
  sta tmp2
  lda py
  asl a
  asl a
  clc
  adc tmp2
  adc px
  sta gcell
  lda gcell
  lsr a
  lsr a
  lsr a
  lsr a
  lsr a
  sta gofhi
  lda gcell
  asl a
  asl a
  asl a
  sta gofflo
  lda dir
  asl a
  clc
  adc gofflo
  sta gofflo
  bcc lv_noinc
  inc gofhi
lv_noinc:
  clc
  lda #<lookup
  adc gofflo
  sta $FA
  lda #>lookup
  adc gofhi        ; adc includes carry from the low-byte add
  sta $FB
  ldy #0
  lda ($FA),y        ; view index (0-81)
  sta vtarg          ; != $FF -> NMI starts writing this view
  lda #<views        ; low byte of address is always 0 (index*256)
  sta $FC
  lda #>views
  adc vtarg
  sta $FD
  lda #0
  sta voff
  rts

nmi:
  pha
  txa
  pha
  tya
  pha
  lda #0
  sta $2003
  lda #$02
  sta $4014
  lda vtarg
  cmp #$FF
  bne nl_go
nl_ret:
  inc nmis
  pla
  tay
  pla
  tax
  pla
  rti
nl_go:
  lda voff
  cmp #240
  bcc nl_write
  jmp nl_flip
nl_write:
  ; PPU addr = hidden nametable + voff*4
  lda ntvis
  eor #1
  asl a
  asl a
  clc
  adc #$20
  sta tmp
  lda voff
  lsr a
  lsr a
  lsr a
  lsr a
  lsr a
  lsr a
  clc
  adc tmp
  sta $2006
  lda voff
  asl a
  asl a
  sta $2006
  ; write 20 packed bytes
  ldy #0
nl_loop:
  lda ($FC),y
  sta tmp2
  lda tmp2
  lsr a
  lsr a
  lsr a
  lsr a
  lsr a
  lsr a
  and #$03
  sta $2007
  lda tmp2
  lsr a
  lsr a
  lsr a
  lsr a
  and #$03
  sta $2007
  lda tmp2
  lsr a
  lsr a
  and #$03
  sta $2007
  lda tmp2
  and #$03
  sta $2007
  iny
  cpy #20
  bcc nl_loop
  ; advance src ptr and voff
  lda $FC
  clc
  adc #20
  sta $FC
  bcc nl_adv
  inc $FD
nl_adv:
  lda voff
  clc
  adc #20
  sta voff
  lda voff
  cmp #240
  bcs nl_flip
  jmp nl_ret
nl_flip:
  lda ntvis
  eor #1
  sta ntvis
  lda ntvis
  asl a
  sta tmp
  lda $2000
  and #$FD
  ora tmp
  sta $2000
  lda #$FF
  sta vtarg
  jmp nl_ret

irq:
  rti

; ---- data ----
pal:
  .byte $0F,$00,$10,$30    ; bg pal0 (view: black, dgray, gray, white)
  .byte $0F,$11,$21,$30    ; bg pal1 (ice/snow blue)
  .byte $0F,$06,$26,$30    ; bg pal2 (red/health)
  .byte $0F,$27,$26,$30    ; bg pal3 (gold/special)
  .byte $0F,$0F,$26,$30    ; spr pal0 (heroine: hair, skin, white)
  .byte $0F,$00,$10,$30    ; spr pal1 (bat/wolf gray)
  .byte $0F,$06,$30,$26    ; spr pal2 (medkit)
  .byte $0F,$11,$21,$30    ; spr pal3 (door blue)

.segment "RODATA"
views:  .incbin "views.bin"
cells:  .incbin "cells.bin"
lookup: .incbin "lookup.bin"
title1: .byte 19,27,25,28,29,17,16,31,18,$FF   ; FROSTCAVE
title2: .byte 26,30,28,21,35,28,29,16,27,29,$FF ; PUSH START
clrmsg: .byte 28,29,16,20,18,35,17,23,18,16,27,$FF ; STAGE CLEAR
clr_addr0: .byte $6A   ; low byte of NT0 text addr ($216A)
clr_addr1: .byte $6A   ; low byte of NT1 text addr ($256A)
ddx:    .byte 0,1,0,255
ddy:    .byte 255,0,1,0

.segment "VECTORS"
  .word nmi, reset, irq

.segment "CHARS"
  .incbin "chr.bin"