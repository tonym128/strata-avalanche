; Frostfang Cavern - third-person pre-rendered 3D adventure (NROM)
.segment "HEADER"
  .byte "NES", $1A, 2, 1, $01, $00

.include "tileids.inc"

.import viewtab
.import gmap
.import walktab
.import walkn
.import views

; ---------------- zero page ----------------
.segment "ZEROPAGE"
frame:  .res 1
pad:    .res 1
padold: .res 1
pidx:   .res 1        ; player walk index (0..walkn-1)
pdir:   .res 1        ; 0=N 1=E 2=S 3=W
pcx:    .res 1        ; player cell x
pcy:    .res 1        ; player cell y
hp:     .res 1
gate:   .res 1        ; gate open flag
moving: .res 1        ; move countdown (0=still)
mdir:   .res 1        ; move direction (0=fwd 1=back)
jumpst: .res 1        ; jump state (0=none,1=air)
shootst:.res 1
anim:   .res 1
hitcd:  .res 1        ; damage cooldown
vsrc_lo:.res 1
vsrc_hi:.res 1
vw_val: .res 1
vw_rem: .res 1
wpos_lo:.res 1
wpos_hi:.res 1
viewdone:.res 1
nbul:   .res 1
nene:   .res 1
gstate: .res 1        ; 0=title 1=play 2=clear 3=over
pwx_lo: .res 1
pwx_hi: .res 1
pwy_lo: .res 1
pwy_hi: .res 1
oam_ptr:.res 1
sp_y:   .res 1
sp_tile:.res 1
sp_attr:.res 1
sp_x:   .res 1
pz_xlo: .res 1
pz_xhi: .res 1
pz_ylo: .res 1
pz_yhi: .res 1
fwd_lo: .res 1
fwd_hi: .res 1
lat_lo: .res 1
lat_hi: .res 1
signneg:.res 1
m_lo:   .res 1
m_hi:   .res 1
pr_sx:  .res 1
pr_sy:  .res 1
pr_sz:  .res 1
pr_vis: .res 1
cur_view:.res 1
tmp8:   .res 1
tmp9:   .res 1
tmp:    .res 1
tmp2:   .res 1
tmp3:   .res 1
tmp4:   .res 1
tmp5:   .res 1
tmp6:   .res 1
tmp7:   .res 1

; ---------------- RAM ----------------
.segment "BSS"
oam:    .res 256       ; $0400 OAM shadow (DMA source)
bullets:.res 32        ; 4 x 8: xlo xhi ylo yhi dir act spare spare
enems:  .res 48        ; 6 x 8: type xlo xhi ylo yhi hp state anim
meds:   .res 8         ; 2 x 4: xlo xhi ylo yhi  (cell-based, act in bit)
; world coords are 8.8 fixed point stored as 16-bit (hi=cells, lo=frac)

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
  ; palettes
  lda #$3F
  sta $2006
  lda #$00
  sta $2006
  ldx #0
: lda paldata,x
  sta $2007
  inx
  cpx #32
  bne :-
  ; sprite palettes at $3F40
  lda #$3F
  sta $2006
  lda #$40
  sta $2006
  ldx #0
: lda sprpaldata,x
  sta $2007
  inx
  cpx #64
  bne :-
  ; clear name table 0 + attrs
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
  ; PPU ctrl: NMI on, BG $0000, sprites 8x16, NT $2000, inc auto
  lda #%10001000
  sta $2000
  lda #0
  sta $2005
  sta $2005
  ; init game state
  lda #0
  sta gstate
  sta frame
  jsr show_title
main:
  lda frame
: cmp frame
  beq :-
  inc frame
  jsr tick
  jmp main

; ---------------- NMI ----------------
nmi:
  pha
  txa
  pha
  tya
  pha
  ; OAM DMA
  lda #<oam
  sta $4014
  ; view wipe writer
  jsr view_write
  pla
  tay
  pla
  tax
  pla
  rti

; ---------------- view writer ----------------
; writes the current view blob (RLE) into $2000+wpos, BUDGET bytes per call
BUDGET = 150
view_write:
  lda wpos_hi
  cmp #4
  bcs :+
  rts                       ; wpos>=1024 done
: lda wpos_hi
  ora #$20
  sta $2006
  lda wpos_lo
  sta $2005
  ldx #BUDGET
vw_loop:
  lda vw_rem
  bne vw_have
  ldy #0
  lda (vsrc_lo),y
  sta vw_val
  iny
  lda (vsrc_lo),y
  sta vw_rem
  clc
  adc vsrc_lo
  sta vsrc_lo
  bcc :+
  inc vsrc_hi
: bne vw_have
  jmp vw_loop               ; (0,0) terminator: skip, read next section
vw_have:
  lda vw_val
  sta $2007
  dec vw_rem
  clc
  lda wpos_lo
  adc #1
  sta wpos_lo
  bcc :+
  inc wpos_hi
: dex
  bne vw_loop
  rts

; set current view from index A (0..178)
set_view:
  asl a
  tax
  lda viewtab,x
  clc
  adc #<views
  sta vsrc_lo
  lda viewtab+1,x
  adc #>views
  sta vsrc_hi
  lda #0
  sta wpos_lo
  sta wpos_hi
  sta vw_rem
  rts

; start a wipe to view index A
start_view:
  jsr set_view
  rts

show_title:
  lda walkn
  asl a
  asl a
  asl a        ; walkn*8 = title index
  jsr set_view
  rts
; ---------------- pad ----------------
; standard parallel read; bit mapping verified at runtime
read_pad:
  lda #$1
  sta $4016
  lda #$0
  sta $4016
  lda $4016
  sta pad
  rts

; pressed = pad & ~padold (active low bits)
; ---------------- tick dispatch ----------------
tick:
  jsr read_pad
  lda gstate
  cmp #0
  bne t1
  jsr tick_title
  rts
t1: cmp #1
  bne t2
  jsr tick_play
  rts
t2: cmp #2
  bne t3
  jsr tick_clear
  rts
t3: jsr tick_over
  rts

tick_title:
  lda pad
  and #$04
  bne :+
  rts
  ; start pressed
  jsr init_game
  lda #1
  sta gstate
  rts

; ---------------- init game ----------------
init_game:
  lda #1
  sta pcx
  lda #4
  sta pcy
  lda #0
  sta pdir
  lda #4
  sta hp
  lda #0
  sta gate
  lda #0
  sta moving
  sta jumpst
  sta shootst
  sta hitcd
  ; player world = cell*256+128
  lda pcx
  asl a
  asl a
  asl a
  asl a
  asl a
  asl a
  asl a
  asl a
  clc
  adc #128
  sta pwx_lo
  lda #0
  adc #0
  sta pwx_hi
  lda pcy
  asl a
  asl a
  asl a
  asl a
  asl a
  asl a
  asl a
  asl a
  clc
  adc #128
  sta pwy_lo
  lda #0
  adc #0
  sta pwy_hi
  ; spawn enemies: 3 bats + 3 wolves
  ldx #0
  ldy #0
L1:
  lda enems_init,y
  beq L2
  sta enems,x
  lda enems_init+1,y
  sta enems+2,x
  lda #128
  sta enems+1,x
  lda enems_init+2,y
  sta enems+4,x
  lda #128
  sta enems+3,x
  lda enems_init,y
  bne L3
  lda #1
  jmp L4
L3:
  lda #2
L4:
  sta enems+5,x
  lda #0
  sta enems+6,x
  sta enems+7,x
  inx
  inx
  inx
  inx
  inx
  inx
  inx
  inx
  tya
  clc
  adc #3
  tay
  jmp L1
L2:
  ; medkits at cells (cellx,celly,active)
  lda #2
  sta meds+0
  lda #6
  sta meds+1
  lda #1
  sta meds+2
  lda #5
  sta meds+4
  lda #3
  sta meds+5
  lda #1
  sta meds+6
  ; show start view
  jsr upd_view
  rts

; ---------------- tick play ----------------
tick_play:
  jsr do_player
  jsr do_enemies
  jsr do_bullets
  jsr do_pickups
  jsr build_oam
  jsr upd_view
  rts

tick_clear:
  lda pad
  and #$04
  bne :+
  rts
  lda #0
  sta gstate
  jsr show_title
  rts

tick_over:
  lda pad
  and #$04
  bne :+
  rts
  lda #0
  sta gstate
  jsr show_title
  rts

B_RIGHT = %00000001
B_LEFT  = %00000010
B_DOWN  = %00000100
B_UP    = %00001000
B_START = %00010000
B_A     = %01000000
B_B     = %00100000
MOVE_LEN = 10
JUMP_LEN = 14
SHOOT_LEN = 12
ESPEED = 5
BSPEED = 14

; ---------------- movement helpers ----------------
fwd_cell:
  ldx pdir
  lda pcx
  clc
  adc dirx,x
  sta tmp3
  lda pcy
  clc
  adc diry,x
  sta tmp4
  rts

back_cell:
  ldx pdir
  lda pcx
  sec
  sbc dirx,x
  sta tmp3
  lda pcy
  sec
  sbc diry,x
  sta tmp4
  rts

gmap_at:                 ; A = gmap(tmp3,tmp4)
  lda tmp4
  asl a
  asl a
  asl a
  clc
  adc tmp3
  tax
  lda gmap,x
  rts

can_walk:                ; Z=0 walkable, Z=1 blocked
  jsr gmap_at
  cmp #0
  beq L5
  cmp #2
  bne L6
  lda gate
  bne L5
L6:
  sec
  rts
L5:
  clc
  rts

set_pworld:
  lda pcx
  asl a
  asl a
  asl a
  asl a
  asl a
  asl a
  asl a
  asl a
  clc
  adc #128
  sta pwx_lo
  lda #0
  adc #0
  sta pwx_hi
  lda pcy
  asl a
  asl a
  asl a
  asl a
  asl a
  asl a
  asl a
  asl a
  clc
  adc #128
  sta pwy_lo
  lda #0
  adc #0
  sta pwy_hi
  rts

; ---------------- do_player ----------------
do_player:
  lda hitcd
  beq :+
  dec hitcd
:
  lda shootst
  beq :+
  dec shootst
:
  lda moving
  bne L7
  lda jumpst
  bne L7
  lda pad
  and #B_B
  bne L8
  lda pad
  and #B_A
  bne L9
  lda pad
  and #B_UP
  bne L10
  lda pad
  and #B_DOWN
  bne L11
  lda pad
  and #B_LEFT
  bne L12
  lda pad
  and #B_RIGHT
  bne L13
  jmp L14
L8:
  lda #SHOOT_LEN
  sta shootst
  jsr fire_bullet
  jmp L14
L12:
  dec pdir
  bpl L15
  lda #3
  sta pdir
L15:
  jsr upd_view
  jmp L14
L13:
  inc pdir
  and #%00000011
  sta pdir
  jsr upd_view
  jmp L14
L10:
  jsr try_move
  jmp L14
L11:
  jsr try_back
  jmp L14
L9:
  jsr try_jump
  jmp L14
L7:
  dec moving
  bne L14
  dec jumpst
  bne L14
  lda #0
  sta moving
L14:
  rts

try_move:
  jsr fwd_cell
  jsr gmap_at
  cmp #3
  bne L16
  lda #2
  sta gstate
  jsr show_clear
  rts
L16:
  jsr can_walk
  bne L17
  rts
L17:
  lda tmp3
  sta pcx
  lda tmp4
  sta pcy
  jsr set_pworld
  lda #MOVE_LEN
  sta moving
  jsr upd_view
  rts

try_back:
  jsr back_cell
  jsr can_walk
  bne L18
  rts
L18:
  lda tmp3
  sta pcx
  lda tmp4
  sta pcy
  jsr set_pworld
  lda #MOVE_LEN
  sta moving
  jsr upd_view
  rts

try_jump:
  jsr fwd_cell
  jsr gmap_at
  cmp #5
  bne L19
  ldx pdir
  lda tmp3
  clc
  adc dirx,x
  sta tmp
  lda tmp4
  clc
  adc diry,x
  sta tmp2
  lda tmp
  sta tmp3
  lda tmp2
  sta tmp4
  jsr can_walk
  bne L20
  rts
L20:
  lda tmp3
  sta pcx
  lda tmp4
  sta pcy
  jsr set_pworld
  lda #JUMP_LEN
  sta jumpst
  jsr upd_view
  rts
L19:
  jsr can_walk
  bne L21
  rts
L21:
  lda tmp3
  sta pcx
  lda tmp4
  sta pcy
  jsr set_pworld
  lda #JUMP_LEN
  sta jumpst
  jsr upd_view
  rts

; ---------------- bullets ----------------
fire_bullet:
  ldx #0
: lda bullets+5,x
  bne L22
  lda #1
  sta bullets+5,x
  lda pwx_lo
  sta bullets,x
  lda pwx_hi
  sta bullets+1,x
  lda pwy_lo
  sta bullets+2,x
  lda pwy_hi
  sta bullets+3,x
  lda pdir
  sta bullets+4,x
  rts
L22:
  inx
  inx
  inx
  inx
  inx
  inx
  inx
  inx
  cpx #32
  bne :-
  rts

do_bullets:
  ldx #0
L23:
  lda bullets+5,x
  beq L24
  ldy bullets+4,x
  cpy #1
  bne L25
  clc
  lda bullets,x
  adc #BSPEED
  sta bullets,x
  bcc :+
  inc bullets+1,x
  jmp L26
L25:
  cpy #3
  bne L27
  sec
  lda bullets,x
  sbc #BSPEED
  sta bullets,x
  bcs :+
  dec bullets+1,x
  jmp L26
L27:
  cpy #2
  bne L28
  clc
  lda bullets+2,x
  adc #BSPEED
  sta bullets+2,x
  bcc :+
  inc bullets+3,x
  jmp L26
L28:
  sec
  lda bullets+2,x
  sbc #BSPEED
  sta bullets+2,x
  bcs :+
  dec bullets+3,x
L26:
  lda bullets+3,x
  asl a
  asl a
  asl a
  clc
  adc bullets+1,x
  tay
  lda gmap,y
  cmp #1
  beq L29
  cmp #3
  beq L29
  cmp #4
  beq L30
  cmp #2
  bne L31
  lda gate
  bne L31
  jmp L29
L30:
  lda #1
  sta gate
  jmp L29
L31:
  ldy #0
L32:
  lda enems+5,y
  beq L33
  sec
  lda bullets,x
  sbc enems+1,y
  sta tmp
  lda bullets+1,x
  sbc enems+2,y
  sta tmp2
  bpl L34
  sec
  lda #0
  sbc tmp
  sta tmp
  lda #0
  sbc tmp2
  sta tmp2
L34:
  lda tmp2
  bne L33
  cmp #60
  bcs L33
  sec
  lda bullets+2,x
  sbc enems+3,y
  sta tmp
  lda bullets+3,x
  sbc enems+4,y
  sta tmp2
  bpl L35
  sec
  lda #0
  sbc tmp
  sta tmp
  lda #0
  sbc tmp2
  sta tmp2
L35:
  lda tmp2
  bne L33
  cmp #60
  bcs L33
  lda enems+5,y
  sec
  sbc #1
  sta enems+5,y
  jmp L29
L33:
  iny
  iny
  iny
  iny
  iny
  iny
  iny
  iny
  cpy #48
  bne L32
L29:
  lda #0
  sta bullets+5,x
L24:
  inx
  inx
  inx
  inx
  inx
  inx
  inx
  inx
  cpx #32
  bne L23
  rts

; ---------------- enemies ----------------
do_enemies:
  ldx #0
L36:
  lda enems+5,x
  beq L37
  ; move X toward player
  sec
  lda pwx_lo
  sbc enems+1,x
  sta tmp
  lda pwx_hi
  sbc enems+2,x
  sta tmp2
  lda tmp2
  bpl L38
  sec
  lda enems+1,x
  sbc #ESPEED
  sta enems+1,x
  bcs L39
  dec enems+2,x
L39:
  sec
  lda enems+1,x
  sbc pwx_lo
  lda enems+2,x
  sbc pwx_hi
  bpl L40
  lda pwx_lo
  sta enems+1,x
  lda pwx_hi
  sta enems+2,x
L40:
  jmp L41
L38:
  clc
  lda enems+1,x
  adc #ESPEED
  sta enems+1,x
  bcc L42
  inc enems+2,x
L42:
  sec
  lda enems+1,x
  sbc pwx_lo
  lda enems+2,x
  sbc pwx_hi
  bcc L40
  lda pwx_lo
  sta enems+1,x
  lda pwx_hi
  sta enems+2,x
L41:
  sec
  lda pwy_lo
  sbc enems+3,x
  sta tmp
  lda pwy_hi
  sbc enems+4,x
  sta tmp2
  lda tmp2
  bpl L43
  sec
  lda enems+3,x
  sbc #ESPEED
  sta enems+3,x
  bcs L44
  dec enems+4,x
L44:
  sec
  lda enems+3,x
  sbc pwy_lo
  lda enems+4,x
  sbc pwy_hi
  bpl L45
  lda pwy_lo
  sta enems+3,x
  lda pwy_hi
  sta enems+4,x
L45:
  jmp L46
L43:
  clc
  lda enems+3,x
  adc #ESPEED
  sta enems+3,x
  bcc L47
  inc enems+4,x
L47:
  sec
  lda enems+3,x
  sbc pwy_lo
  lda enems+4,x
  sbc pwy_hi
  bcc L45
  lda pwy_lo
  sta enems+3,x
  lda pwy_hi
  sta enems+4,x
L46:
  lda hitcd
  bne L37
  sec
  lda pwx_lo
  sbc enems+1,x
  sta tmp
  lda pwx_hi
  sbc enems+2,x
  sta tmp2
  bpl L48
  sec
  lda #0
  sbc tmp
  sta tmp
  lda #0
  sbc tmp2
  sta tmp2
L48:
  lda tmp2
  bne L37
  cmp #70
  bcs L37
  sec
  lda pwy_lo
  sbc enems+3,x
  sta tmp
  lda pwy_hi
  sbc enems+4,x
  sta tmp2
  bpl L49
  sec
  lda #0
  sbc tmp
  sta tmp
  lda #0
  sbc tmp2
  sta tmp2
L49:
  lda tmp2
  bne L37
  cmp #70
  bcs L37
  dec hp
  lda #90
  sta hitcd
  lda hp
  bne L37
  lda #3
  sta gstate
  jsr show_over
L37:
  inx
  inx
  inx
  inx
  inx
  inx
  inx
  inx
  cpx #48
  bne L36
  rts

; ---------------- pickups ----------------
do_pickups:
  ldx #0
L50:
  lda meds+2,x
  beq L51
  lda meds+0,x
  cmp pcx
  bne L51
  lda meds+1,x
  cmp pcy
  bne L51
  lda hp
  cmp #4
  bcs L51
  inc hp
  lda #0
  sta meds+2,x
L51:
  inx
  inx
  inx
  inx
  cpx #8
  bne L50
  rts

; ---------------- projection ----------------
; input: pz_xlo/hi, pz_ylo/hi (world 8.8). output pr_sx,pr_sy,pr_sz,pr_vis
proj:
  sec
  lda pwx_lo
  sbc pz_xlo
  sta tmp6
  lda pwx_hi
  sbc pz_xhi
  sta tmp7
  sec
  lda pwy_lo
  sbc pz_ylo
  sta tmp8
  lda pwy_hi
  sbc pz_yhi
  sta tmp9
  lda pdir
  cmp #1
  bne L52
  lda tmp6
  sta fwd_lo
  lda tmp7
  sta fwd_hi
  lda tmp8
  sta lat_lo
  lda tmp9
  sta lat_hi
  jmp L53
L52:
  cmp #2
  bne L54
  lda tmp8
  sta fwd_lo
  lda tmp9
  sta fwd_hi
  sec
  lda #0
  sbc tmp6
  sta lat_lo
  lda #0
  sbc tmp7
  sta lat_hi
  jmp L53
L54:
  cmp #3
  bne L55
  sec
  lda #0
  sbc tmp6
  sta fwd_lo
  lda #0
  sbc tmp7
  sta fwd_hi
  sec
  lda #0
  sbc tmp8
  sta lat_lo
  lda #0
  sbc tmp9
  sta lat_hi
  jmp L53
L55:
  sec
  lda #0
  sbc tmp8
  sta fwd_lo
  lda #0
  sbc tmp9
  sta fwd_hi
  lda tmp6
  sta lat_lo
  lda tmp7
  sta lat_hi
L53:
  lda fwd_hi
  bpl L56
  lda #0
  sta pr_vis
  rts
L56:
  lda fwd_lo
  cmp #17
  bcs L57
  lda #0
  sta pr_vis
  rts
L57:
  lda #1
  sta pr_vis
  sec
  lda fwd_lo
  sbc #<640
  lda fwd_hi
  sbc #>640
  bcs L58
  sec
  lda fwd_lo
  sbc #<384
  lda fwd_hi
  sbc #>384
  bcs L59
  lda #10
  sta tmp3
  lda #150
  sta tmp4
  lda #0
  sta pr_sz
  jmp L60
L59:
  lda #24
  sta tmp3
  lda #172
  sta tmp4
  lda #1
  sta pr_sz
  jmp L60
L58:
  lda #44
  sta tmp3
  lda #196
  sta tmp4
  lda #1
  sta pr_sz
L60:
  lda lat_hi
  bpl L61
  sec
  lda #0
  sbc lat_lo
  sta lat_lo
  lda #0
  sbc lat_hi
  sta lat_hi
  lda #1
  sta signneg
  jmp L62
L61:
  lda #0
  sta signneg
L62:
  lda #0
  sta m_lo
  sta m_hi
  ldx #8
: asl lat_lo
  rol lat_hi
  bcc :+
  clc
  lda m_lo
  adc tmp3
  sta m_lo
  lda m_hi
  adc #0
  sta m_hi
: dex
  bne :-
  lda m_hi
  lda signneg
  beq L63
  eor #$FF
  adc #1
L63:
  clc
  adc #128
  sta pr_sx
  lda pr_sz
  beq L64
  lda tmp4
  sec
  sbc #16
  sta pr_sy
  rts
L64:
  lda tmp4
  sec
  sbc #8
  sta pr_sy
  rts

add_sprite:
  ldx oam_ptr
  lda sp_y
  sta oam,x
  lda sp_tile
  sta oam+1,x
  lda sp_attr
  sta oam+2,x
  lda sp_x
  sta oam+3,x
  inc oam_ptr
  inc oam_ptr
  inc oam_ptr
  inc oam_ptr
  rts

; ---------------- hero sprite ----------------
draw_hero:
  lda jumpst
  bne L65
  lda shootst
  bne L66
  lda moving
  bne L67
  lda #HERO_IDLE_0
  jmp L68
L65:
  lda #HERO_JUMP_0
  jmp L68
L66:
  lda #HERO_SHOOT_0
  jmp L68
L67:
  inc anim
  lda anim
  and #1
  bne L69
  lda #HERO_WALK1_0
  jmp L68
L69:
  lda #HERO_WALK2_0
L68:
  sta sp_tile
  lda #172
  sta sp_y
  lda #120
  sta sp_x
  lda #0
  sta sp_attr
  jsr add_sprite
  lda sp_tile
  clc
  adc #2
  sta sp_tile
  lda #128
  sta sp_x
  jsr add_sprite
  rts

; ---------------- build OAM ----------------
build_oam:
  lda #0
  sta oam_ptr
  jsr draw_hero
  ; enemies
  ldx #0
L70:
  lda enems+5,x
  beq L71
  lda enems+1,x
  sta pz_xlo
  lda enems+2,x
  sta pz_xhi
  lda enems+3,x
  sta pz_ylo
  lda enems+4,x
  sta pz_yhi
  jsr proj
  lda pr_vis
  beq L71
  lda frame
  and #8
  sta tmp5
  lda enems,x
  beq L72
  lda pr_sz
  beq L73
  lda tmp5
  bne L74
  lda #WOLF_F1_0
  jmp L75
L74:
  lda #WOLF_F2_0
  jmp L75
L73:
  lda #WOLF_F1S
  jmp L75
L72:
  lda pr_sz
  beq L76
  lda tmp5
  bne L77
  lda #BAT_F1_0
  jmp L78
L77:
  lda #BAT_F2_0
  jmp L78
L76:
  lda #BAT_F1S
L78:
  lda #1
  sta sp_attr
  jmp L79
L75:
  lda #2
  sta sp_attr
L79:
  lda pr_sz
  beq L80
  lda pr_sx
  sec
  sbc #8
  sta sp_x
  lda pr_sy
  sta sp_y
  jsr add_sprite
  lda sp_tile
  clc
  adc #2
  sta sp_tile
  lda pr_sx
  sta sp_x
  jsr add_sprite
  jmp L71
L80:
  lda pr_sx
  sec
  sbc #4
  sta sp_x
  lda pr_sy
  sta sp_y
  jsr add_sprite
L71:
  inx
  inx
  inx
  inx
  inx
  inx
  inx
  inx
  cpx #48
  bne L70
  ; bullets
  ldx #0
L81:
  lda bullets+5,x
  beq L82
  lda bullets,x
  sta pz_xlo
  lda bullets+1,x
  sta pz_xhi
  lda bullets+2,x
  sta pz_ylo
  lda bullets+3,x
  sta pz_yhi
  jsr proj
  lda pr_vis
  beq L82
  lda #BULLET
  sta sp_tile
  lda #3
  sta sp_attr
  lda pr_sx
  sec
  sbc #4
  sta sp_x
  lda pr_sy
  sta sp_y
  jsr add_sprite
L82:
  inx
  inx
  inx
  inx
  inx
  inx
  inx
  inx
  cpx #32
  bne L81
  ; medkits
  ldx #0
L83:
  lda meds+2,x
  beq L84
  lda meds+0,x
  asl a
  asl a
  asl a
  asl a
  asl a
  asl a
  asl a
  asl a
  clc
  adc #128
  sta pz_xlo
  lda #0
  adc #0
  sta pz_xhi
  lda meds+1,x
  asl a
  asl a
  asl a
  asl a
  asl a
  asl a
  asl a
  asl a
  clc
  adc #128
  sta pz_ylo
  lda #0
  adc #0
  sta pz_yhi
  jsr proj
  lda pr_vis
  beq L84
  lda #MED
  sta sp_tile
  lda #3
  sta sp_attr
  lda pr_sx
  sec
  sbc #4
  sta sp_x
  lda pr_sy
  sta sp_y
  jsr add_sprite
L84:
  inx
  inx
  inx
  inx
  cpx #8
  bne L83
  ; hearts
  ldx #0
L85:
  cpx hp
  bcs L86
  lda #HEART_FULL
  jmp L87
L86:
  lda #HEART_EMPTY
L87:
  sta sp_tile
  lda #3
  sta sp_attr
  txa
  asl a
  asl a
  clc
  adc #8
  sta sp_x
  lda #8
  sta sp_y
  jsr add_sprite
  inx
  cpx #4
  bne L85
  rts

; ---------------- view ----------------
find_pidx:
  ldx #0
  lda walkn
  asl a
  sta tmp5
: cpx tmp5
  bcs L88
  lda walktab,x
  cmp pcx
  bne L89
  inx
  lda walktab,x
  cmp pcy
  beq L90
  inx
L89:
  inx
  jmp :-
L90:
  txa
  lsr a
  rts
L88:
  lda #0
  rts

upd_view:
  jsr find_pidx
  asl a
  asl a
  asl a
  sta tmp
  lda pdir
  asl a
  clc
  adc tmp
  clc
  adc gate
  cmp cur_view
  beq L91
  sta cur_view
  jsr set_view
L91:
  rts

show_clear:
  lda walkn
  asl a
  asl a
  asl a
  clc
  adc #1
  jsr set_view
  rts

show_over:
  lda walkn
  asl a
  asl a
  asl a
  clc
  adc #2
  jsr set_view
  rts

.segment "RODATA"
dirx:   .byte 0, 1, 0, 255
diry:   .byte 255, 0, 1, 0
enems_init:
  .byte 0, 4, 4
  .byte 0, 5, 3
  .byte 0, 3, 5
  .byte 1, 5, 6
  .byte 1, 2, 6
  .byte 1, 6, 4
  .byte 0
paldata:
  .byte $0F, $12, $21, $30   ; pal0 ice
  .byte $0F, $30, $27, $17   ; pal1 snow floor
  .byte $0F, $07, $17, $16   ; pal2 rock
  .byte $0F, $16, $28, $1A   ; pal3 accent
sprpaldata:
  .byte $0F, $21, $36, $07, 0,0,0,0,0,0,0,0,0,0,0,0  ; hero
  .byte $0F, $00, $16, $27, 0,0,0,0,0,0,0,0,0,0,0,0  ; bat
  .byte $0F, $07, $17, $30, 0,0,0,0,0,0,0,0,0,0,0,0  ; wolf
  .byte $0F, $16, $28, $36, 0,0,0,0,0,0,0,0,0,0,0,0  ; items
