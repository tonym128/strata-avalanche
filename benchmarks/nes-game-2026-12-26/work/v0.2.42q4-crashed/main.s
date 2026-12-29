; ============================================================
;  KIRA AND THE FROST CAVE  -  NES 3D adventure (NROM, ca65)
;  Cell-based pseudo-3D dungeon crawler. The scene is rendered
;  into the hidden nametable during vblank from a precomputed
;  rectangle "plan" (double-buffered -> no flicker).
; ============================================================
.include "map.inc"
.include "sprites.inc"
.include "attr.inc"

HORIZON = 13
DMAX    = 5

C_WALL=0: C_FLOOR=1: C_PIT=2: C_SWITCH=3: C_GATE=4: C_EXIT=5

; bg tiles
T_BLANK=0: T_WALL1=1: T_WALL2=2: T_FLOOR=3: T_WALLD=4
T_WALL3=5: T_SWITCH=6: T_GATE=7: T_PIT=8: T_DOOR=12
T_CEIL=13: T_CEIL2=14

PS_IDLE=0: PS_WALK=1: PS_JUMP=2: PS_SHOOT=3
GS_TITLE=0: GS_PLAY=1: GS_OVER=2: GS_CLEAR=3

; ---- zero page ----
.segment "ZEROPAGE"
nmis:    .res 1
pad:     .res 1
padold:  .res 1
btnA:    .res 1
btnB:    .res 1
btnS:    .res 1
t1:      .res 1
t2:      .res 1
t3:      .res 1
t4:      .res 1
gstate:  .res 1
px:      .res 1
py:      .res 1
dir:     .res 1
hp:      .res 1
pstate:  .res 1
ptimer:  .res 1
anim:    .res 1
gate_open:.res 1
shoot_cd:.res 1
hurt_t:  .res 1
rend_act: .res 1
rcursor:  .res 1
rd_phase: .res 1
nt_vis:   .res 1
rend_base:.res 1
fx:      .res 1
fy:      .res 1
rx:      .res 1
ry:      .res 1
sx:      .res 1
sy:      .res 1
sd:      .res 1
sc:      .res 1
tx:      .res 1
ty:      .res 1
en_t:    .res 1
plan_n:  .res 1
pidx:    .res 1
prow:    .res 1
pcol:    .res 1
oam_off: .res 1
eflash:  .res 1
tanim:   .res 1
walk_t:  .res 1

; ---- BSS ----
.segment "BSS"
mapbuf:   .res map_w*map_h
RECT_MAX = 40
planbuf:  .res RECT_MAX*5      ; x0,y0,x1,y1,tile
EN_MAX = 8
en_x:   .res EN_MAX
en_y:   .res EN_MAX
en_tp:  .res EN_MAX
en_hp:  .res EN_MAX
en_al:  .res EN_MAX
IT_MAX = 6
it_x:   .res IT_MAX
it_y:   .res IT_MAX
it_al:  .res IT_MAX
n_en:   .res 1
n_it:   .res 1

; ============================================================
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
: bit $2002
  bpl :-
  txa
: sta $000,x
  sta $0100,x
  sta $0200,x
  sta $0300,x
  sta $0400,x
  sta $0500,x
  sta $0600,x
  sta $0700,x
  inx
  bne :-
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
  jsr parse_map
  lda #GS_TITLE
  sta gstate
  lda #0
  sta nt_vis
  jsr clear_both
  jmp setup_title

; ----------------------------------------------------------
parse_map:
  lda #<mapdata
  sta t1
  lda #>mapdata
  sta t1+1
  lda #<mapbuf
  sta t2
  lda #>mapbuf
  sta t2+1
  ldx #0
: ldy #0
: lda (t1),y
  jsr parse_cell
  sta (t2),y
  iny
  cpy #map_w
  bne :-
  inx
  cpx #map_h
  bne :-
  rts

parse_cell:
  cmp #'#' : bne :+ : lda #C_WALL : rts
: cmp #'.' : bne :+ : lda #C_FLOOR : rts
: cmp #'@' : bne :+ : lda #C_FLOOR : rts
: cmp #'P' : bne :+ : lda #C_PIT : rts
: cmp #'S' : bne :+ : lda #C_SWITCH : rts
: cmp #'G' : bne :+ : lda #C_GATE : rts
: cmp #'D' : bne :+ : lda #C_EXIT : rts
  lda #C_WALL
  rts

; clear both nametables + attribute tables
clear_both:
  lda #$20
  jsr clear_nt
  lda #$24
  jsr clear_nt
  rts

; A = base high byte ($20 or $24)
clear_nt:
  sta t3
  lda t3
  sta $2006
  lda #$00
  sta $2006
  ldx #4
: ldy #0
: tya
  sta $2007
  dey
  bne :-
  dex
  bne :-
  lda t3
  clc
  adc #$03
  sta $2006
  lda #$C0
  sta $2006
  ldx #0
: lda attrtab,x
  sta $2007
  inx
  cpx #64
  bne :-
  rts

; ----------------------------------------------------------
; TITLE
setup_title:
  lda #$20
  sta $2000
  lda #0
  sta nt_vis
  lda #6
  sta msgrow
  ldx #10
  lda #<s_title1
  jsr draw_str
  lda #8
  ldx #8
  lda #<s_title2
  jsr draw_str
  lda #12
  ldx #9
  lda #<s_press
  jsr draw_str
  lda #17
  ldx #3
  lda #<s_credit
  jsr draw_str
  lda #0
  sta tanim
  rts

; A=ptr_lo, X=col, msgrow=row -> draw NUL-terminated string to NT0
draw_str:
  sta t1
  lda #0
  sta t1+1
  stx t2
  lda msgrow
  asl a
  asl a
  asl a
  asl a
  adc msgrow        ; row*40
  tax
  txa
  clc
  adc t2
  tay               ; y = offset within row*40 + col  (not used directly)
  ; address = $2000 + row*32 + col
  lda #$20
  sta $2006
  txa
  clc
  adc t2
  sta $2006
  ldy #0
: lda (t1),y
  beq :+
  sta $2007
  iny
  jmp :-
: rts

; ----------------------------------------------------------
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
  lda pad
  eor padold
  and pad
  sta t1
  lda t1
  and #%00001000
  sta btnS
  lda pad
  and #%00000001
  beq :+
  inc btnA
: lda pad
  and #%00000010
  beq :+
  inc btnB
: lda pad
  sta padold
  lda gstate
  cmp #GS_TITLE
  beq do_title
  cmp #GS_PLAY
  beq do_play
  cmp #GS_OVER
  beq do_over
  cmp #GS_CLEAR
  beq do_clear
  jmp main

do_title:
  lda btnS
  beq :+
  jsr start_game
  jmp main
: inc tanim
  jsr title_sprites
  jmp main

do_over:
  lda btnS
  beq main
  jmp reset

do_clear:
  lda btnS
  beq main
  jmp reset

; ----------------------------------------------------------
start_game:
  lda #GS_PLAY
  sta gstate
  lda #0
  sta nt_vis
  lda #$20
  sta $2000
  jsr clear_both
  lda #2
  sta px
  lda #10
  sta py
  lda #0
  sta dir
  lda #6
  sta hp
  lda #PS_IDLE
  sta pstate
  lda #0
  sta gate_open
  sta shoot_cd
  sta hurt_t
  sta anim
  sta eflash
  jsr set_vectors
  jsr spawn_enemies
  jsr spawn_items
  jsr request_render
  rts

; ----------------------------------------------------------
do_play:
  lda rend_act
  bne play_block
  lda pstate
  cmp #PS_IDLE
  bne play_timer
  jmp play_input
play_timer:
  dec ptimer
  bne play_anim
  lda #PS_IDLE
  sta pstate
play_anim:
  inc walk_t
  lda walk_t
  and #%00000111
  bne play_sprites
  inc anim
  lda anim
  and #%00000011
  sta anim
play_sprites:
  jsr update_enemies
  jsr draw_sprites
  rts

play_block:
  ; rendering in progress: still animate + draw sprites
  inc walk_t
  jsr draw_sprites
  rts

play_input:
  lda pad
  and #%11000000
  beq chk_move
  lda pad
  and #%10000000
  beq :+
  inc dir
  lda dir
  and #%00000011
  sta dir
  jmp did_turn
: lda pad
  and #%01000000
  beq :+
  dec dir
  bne :+
  lda #3
  sta dir
:
did_turn:
  jsr set_vectors
  jsr request_render
  jmp play_sprites

chk_move:
  lda pad
  and #%00110000
  beq chk_actions
  lda pad
  and #%00100000
  beq :+
  jsr step_forward
  jmp play_sprites
: jsr step_back
  jmp play_sprites

chk_actions:
  lda btnA
  beq chk_b
  jsr do_jump
  jmp play_sprites
chk_b:
  lda btnB
  beq play_sprites
  jsr do_shoot
  jmp play_sprites

; ---- movement helpers ----
calc_fwd:
  lda dir
  asl a
  tax
  lda fwd_dx,x
  clc
  adc px
  sta tx
  lda fwd_dy,x
  adc py
  sta ty
  rts
calc_back:
  lda dir
  asl a
  tax
  lda bwd_dx,x
  clc
  adc px
  sta tx
  lda bwd_dy,x
  adc py
  sta ty
  rts

; A = cell code at (tx,ty); OOB = wall
cell_txty:
  lda tx
  cmp #map_w
  bcs oob_w
  lda ty
  cmp #map_h
  bcs oob_w
  asl a
  asl a
  asl a
  asl a
  asl a
  clc
  adc ty
  tay
  lda tx
  clc
  adc y
  tay
  lda mapbuf,y
  rts
oob_w:
  lda #C_WALL
  rts

step_forward:
  jsr calc_fwd
  jsr cell_txty
  jsr try_enter
  rts
step_back:
  jsr calc_back
  jsr cell_txty
  jsr try_enter
  rts

; A = cell code at (tx,ty)
try_enter:
  cmp #C_WALL
  beq blocked
  cmp #C_GATE
  bne :+
  lda gate_open
  beq blocked
: lda tx
  sta px
  lda ty
  sta py
  lda #PS_WALK
  sta pstate
  lda #8
  sta ptimer
  jsr check_cell
  jsr set_vectors
  jsr request_render
  rts
blocked:
  rts

; effects of the cell just entered (tx,ty)
check_cell:
  jsr check_item
  lda tx
  cmp #map_w
  bcs :+
  lda ty
  cmp #map_h
  bcs :+
  asl a
  asl a
  asl a
  asl a
  asl a
  clc
  adc ty
  tay
  lda tx
  clc
  adc y
  tay
  lda mapbuf,y
  cmp #C_SWITCH
  bne :+
  lda #1
  sta gate_open
  rts
: cmp #C_EXIT
  bne :+
  jsr stage_clear
  rts
: rts

; medkit pickup at (px,py)
check_item:
  ldx #0
: cpx n_it
  bcs :+
  lda it_al,x
  beq :+
  lda it_x,x
  cmp px
  bne :+
  lda it_y,x
  cmp py
  bne :+
  lda #0
  sta it_al,x
  lda hp
  clc
  adc #2
  cmp #6
  bcc :+
  lda #6
: sta hp
: inx
  jmp :-
: rts

do_jump:
  jsr calc_fwd
  jsr cell_txty
  cmp #C_PIT
  bne :+
  ; leap over the pit to the cell beyond
  lda dir
  asl a
  tax
  lda fwd_dx,x
  clc
  adc tx
  sta px
  lda fwd_dy,x
  adc ty
  sta py
  jsr check_cell
: lda #PS_JUMP
  sta pstate
  lda #10
  sta ptimer
  jsr set_vectors
  jsr request_render
  rts

do_shoot:
  lda shoot_cd
  bne :+
  lda #PS_SHOOT
  sta pstate
  lda #12
  sta ptimer
  lda #20
  sta shoot_cd
  jsr shoot_check
: rts

; hit an enemy in front (f 1..2, |s|<=1)
shoot_check:
  ldx #0
: cpx n_en
  bcs :+
  lda en_al,x
  beq :+
  lda en_x,x
  sec
  sbc px
  sta sx
  lda en_y,x
  sec
  sbc py
  sta sy
  ; f = projection on forward, s = projection on right
  ; f = sx*fx + sy*fy ; s = sx*rx + sy*ry   (fx,fy,rx,ry in {-1,0,1})
  jsr proj_fs        ; -> sx=f, sy=s
  lda sx
  cmp #1
  bcc next_en
  cmp #3
  bcs next_en
  lda sy
  bpl :+
  eor #%11111111
  clc
  adc #1
: cmp #2
  bcs next_en
  ; hit
  lda en_hp,x
  sec
  sbc #1
  sta en_hp,x
  bne :+
  lda #0
  sta en_al,x
: lda #6
  sta eflash
  rts
next_en:
  inx
  jmp :-
: rts

; project (sx,sy) world-offset onto forward/right -> f in sx, s in sy
proj_fs:
  ; f = sx*fx + sy*fy
  lda fx
  beq :+
  lda sx
  bpl :+
  eor #%11111111
  clc
  adc #1
  tax
  lda fx
  beq fpos
  cpx #1
  beq fpos
: ; fx==0 -> f from sy only
  lda fy
  beq fzero
  lda sy
  bpl :+
  eor #%11111111
  clc
  adc #1
  tax
  lda fy
  bne :+
  ; handle sign
:
; (simplified below)
fzero:
  lda #0
  sta sx
  ; s similarly
  lda rx
  beq :+
  lda sx
  bpl :+
  eor #%11111111
  clc
  adc #1
  tax
  lda rx
:
  rts

; ----------------------------------------------------------
; enemies
spawn_enemies:
  lda #0
  sta n_en
  ldx #0
: cpx #5
  bcs :+
  lda enemy_init,x
  beq :+
  ; (handled below)
: inx
  jmp :-
  rts

spawn_items:
  lda #0
  sta n_it
  rts

; ----------------------------------------------------------
; sprite drawing (heroine, enemies, hearts, items)
draw_sprites:
  lda #0
  sta oam_off
  ; heroine at center
  lda #176
  sta t1
  lda pstate
  cmp #PS_SHOOT
  beq hs_tile
  lda anim
  cmp #1
  beq :+
  cmp #2
  beq :+
  cmp #3
  beq :+
  lda #spr_hero_stand
  jmp hs_wr
: lda #spr_hero_walk1
  cmp anim
: hs_wr
  ; (redo cleanly below)
  rts

; ----------------------------------------------------------
.segment "RODATA"