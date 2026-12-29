; FROSTFANG - 3D cave adventure for NES
.segment "HEADER"
  .byte "NES", $1A, 2, 1, $01, $00

MAP_W  = 14
MAP_H  = 11
EN_MAX = 8
BU_MAX = 4
IT_MAX = 8
ST_TITLE = 0
ST_PLAY  = 1
ST_GAMEOVER = 2
ST_CLEAR = 3
JUMP_TIME = 20
SHOOT_TIME = 14
MOVE_CD = 10
TURN_CD = 6
PAD_A = $01
PAD_B = $02
PAD_START = $08
PAD_UP = $10
PAD_DOWN = $20
PAD_LEFT = $40
PAD_RIGHT = $80
; switch/door/gate cells
SW_X = 8
SW_Y = 4
DO_X = 10
DO_Y = 7
GA_X = 4
GA_Y = 6
DOOR_OFF = 10*8+7   ; not used, kept simple

.segment "ZEROPAGE"
tmp1: .res 1
tmp2: .res 1
tmp3: .res 1
tmp4: .res 1
tmp5: .res 1
tmp6: .res 1
tmp7: .res 1
tmp8: .res 1
pad:  .res 1
padold: .res 1
sb_ptr: .res 2

.segment "BSS"
gs_state: .res 1
gs_px: .res 1
gs_py: .res 1
gs_dir: .res 1
gs_health: .res 1
gs_gate: .res 1
gs_switch: .res 1
gs_kills: .res 1
gs_frame: .res 1
gs_walk: .res 1
gs_jumpt: .res 1
gs_shoott: .res 1
gs_inv: .res 1
gs_msgt: .res 1
gs_movecd: .res 1
gs_turncd: .res 1
gs_moved: .res 1
gs_disp: .res 1        ; nametable currently displayed (0/1)

; view renderer
vw_ptr: .res 2
vw_step: .res 1
vw_x: .res 1
vw_y: .res 1
vw_cnt: .res 1
vw_busy: .res 1
vw_flip: .res 1
ntb_lo: .res 1
ntb_hi: .res 1
sp_ptr: .res 2         ; specials read pointer
at_i: .res 1

; screen builder (title/gameover/clear), rendering-off build
sb_tgt: .res 1

en_n: .res 1
en_cx: .res EN_MAX
en_cy: .res EN_MAX
en_type: .res EN_MAX
en_hp: .res EN_MAX
en_al: .res EN_MAX
en_t: .res EN_MAX

bu_n: .res 1
bu_cx: .res BU_MAX
bu_cy: .res BU_MAX
bu_sub: .res BU_MAX

it_n: .res 1
it_x: .res IT_MAX
it_y: .res IT_MAX
it_on: .res IT_MAX

.segment "BSS"
hud_buf: .res 192

.segment "CODE"

; ============================ RESET ============================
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
  ; clear nt0 + nt1 (tiles+attrs)
  lda #$20
  sta $2006
  lda #$00
  sta $2006
  ldx #0
  ldy #4
: sta $2007
  inx
  bne :-
  dey
  bne :-
  lda #$24
  sta $2006
  lda #$00
  sta $2006
  ldx #0
  ldy #4
: sta $2007
  inx
  bne :-
  dey
  bne :-
  ; attrs all palette 0
  lda #$23
  sta $2006
  lda #$C0
  sta $2006
  ldx #64
: lda #0
  sta $2007
  dex
  bne :-
  lda #$27
  sta $2006
  lda #$C0
  sta $2006
  ldx #64
: lda #0
  sta $2007
  dex
  bne :-
  lda #%10001000
  sta $2000
  lda #%00011110
  sta $2001
  lda #0
  sta $2005
  sta $2005
  lda #0
  sta gs_disp

  jsr game_init
  lda #ST_TITLE
  sta gs_state
  lda #1
  jsr build_screen      ; build title into nt1
  lda #1
  jsr flip_to           ; display nt1
title_wait:
  jmp main

; ============================ MAIN LOOP ============================
main:
: bit $2002
  bpl :-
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
  sta tmp1
  lda pad
  sta padold
  ; flip pending?
  lda vw_flip
  beq lbl_237_noflip
  lda #0
  sta vw_flip
  lda gs_disp
  eor #1
  sta gs_disp
  asl a
  clc
  adc #$88
  sta $2000
lbl_237_noflip:
  lda gs_state
  cmp #ST_TITLE
  beq do_title
  cmp #ST_PLAY
  beq do_play
  cmp #ST_GAMEOVER
  beq do_gameover
  cmp #ST_CLEAR
  beq do_clear
  jmp main

do_title:
  lda tmp1
  and #PAD_START
  bne :+
  jmp main
: jsr game_init
  lda #ST_PLAY
  sta gs_state
  jsr build_hud
  jsr start_view
  jmp main

do_gameover:
  lda tmp1
  and #PAD_START
  bne :+
  jmp main
: jmp reset

do_clear:
  lda tmp1
  and #PAD_START
  bne :+
  jmp main
: jsr game_init
  lda #ST_TITLE
  sta gs_state
  lda #1
  jsr build_screen
  lda #1
  jsr flip_to
  jmp main

; ============================ PLAY ============================
do_play:
  inc gs_frame
  dec gs_movecd
  bpl :+
  lda #0
  sta gs_movecd
: dec gs_turncd
  bpl :+
  lda #0
  sta gs_turncd
: lda gs_jumpt
  beq lbl_296_1
  dec gs_jumpt
lbl_296_1:
  lda gs_shoott
  beq lbl_300_2
  dec gs_shoott
lbl_300_2:
  lda gs_inv
  beq lbl_304_3
  dec gs_inv
lbl_304_3:
  lda gs_msgt
  beq lbl_310_4
  dec gs_msgt
  bne lbl_310_4
  jsr hud_clear_msg
lbl_310_4:
  lda tmp1
  and #PAD_LEFT
  bne in_left
  lda tmp1
  and #PAD_RIGHT
  beq GLsk1
  jmp in_right
GLsk1:
  lda tmp1
  and #PAD_A
  beq GLsk2
  jmp in_jump
GLsk2:
  lda tmp1
  and #PAD_B
  beq GLsk3
  jmp in_shoot
GLsk3:
  ; held walk
  lda gs_movecd
  bne lbl_361_nowalk
  lda pad
  and #PAD_UP
  bne lbl_335_fwd
  lda pad
  and #PAD_DOWN
  bne lbl_346_back
  lda #0
  sta gs_walk
  jmp play_common
lbl_335_fwd:
  lda gs_dir
  jsr step_cell
  bcs lbl_357_blocked
  jsr apply_cell
  lda #MOVE_CD
  sta gs_movecd
  lda #1
  sta gs_walk
  jsr view_changed
  jmp play_common
lbl_346_back:
  lda gs_dir
  jsr back_cell
  bcs lbl_357_blocked
  jsr apply_cell
  lda #MOVE_CD
  sta gs_movecd
  lda #1
  sta gs_walk
  jsr view_changed
  jmp play_common
lbl_357_blocked:
  lda #0
  sta gs_walk
  jmp play_common
lbl_361_nowalk:
  jmp play_common

in_left:
  lda gs_turncd
  bne lbl_375_skip
  lda #TURN_CD
  sta gs_turncd
  dec gs_dir
  bpl :+
  lda #3
: sta gs_dir
  jsr view_changed
  jmp play_common
lbl_375_skip:
  jmp play_common

in_right:
  lda gs_turncd
  bne lbl_389_skip
  lda #TURN_CD
  sta gs_turncd
  inc gs_dir
  lda gs_dir
  and #3
  sta gs_dir
  jsr view_changed
  jmp play_common
lbl_389_skip:
  jmp play_common

in_jump:
  lda gs_jumpt
  bne lbl_398_skip
  lda #JUMP_TIME
  sta gs_jumpt
  jsr try_leap
lbl_398_skip:
  jmp play_common

in_shoot:
  lda gs_shoott
  bne lbl_407_skip
  lda #SHOOT_TIME
  sta gs_shoott
  jsr spawn_bullet
lbl_407_skip:
  jmp play_common

view_changed:
  lda #1
  sta gs_moved
  rts

play_common:
  jsr update_enemies
  jsr update_bullets
  jsr update_items
  jsr check_triggers
  lda gs_health
  bne lbl_429_alive
  lda #ST_GAMEOVER
  sta gs_state
  lda #1
  jsr build_screen
  lda #1
  jsr flip_to
  rts
lbl_429_alive:
  lda gs_moved
  beq lbl_435_norender
  lda #0
  sta gs_moved
  jsr start_view
lbl_435_norender:
  jsr update_sprites
  rts

; ---- cell helpers ----
; step_cell/back_cell: dir in A; result tmp3/tmp4; carry=1 blocked
step_cell:
  pha
  jsr dir_delta
  pla
  lda gs_px
  clc
  adc tmp1
  sta tmp3
  lda gs_py
  clc
  adc tmp2
  sta tmp4
  jmp cell_check

back_cell:
  pha
  jsr dir_delta
  pla
  lda gs_px
  sec
  sbc tmp1
  sta tmp3
  lda gs_py
  sec
  sbc tmp2
  sta tmp4
  jmp cell_check

step_cell2:
  pha
  jsr dir_delta
  pla
  lda gs_px
  clc
  adc tmp1
  adc tmp1
  sta tmp3
  lda gs_py
  clc
  adc tmp2
  adc tmp2
  sta tmp4
  jmp cell_check

dir_delta:
  lda gs_dir
  asl a
  tax
  lda dir_dx,x
  sta tmp1
  lda dir_dy,x
  sta tmp2
  rts

; cell_check: tmp3/tmp4. carry=1 if blocked.
; side effects: door -> ST_CLEAR; switch -> press.
cell_check:
  lda tmp3
  cmp #MAP_W
  bcs lbl_563_blocked
  lda tmp4
  cmp #MAP_H
  bcs lbl_563_blocked
  ; door?
  lda tmp3
  cmp #DO_X
  bne lbl_519_notdoor
  lda tmp4
  cmp #DO_Y
  bne lbl_519_notdoor
  lda #ST_CLEAR
  sta gs_state
  lda #1
  jsr build_screen
  lda #1
  jsr flip_to
  sec
  rts
lbl_519_notdoor:
  ; switch?
  lda gs_switch
  bne lbl_537_notswitch
  lda tmp3
  cmp #SW_X
  bne lbl_537_notswitch
  lda tmp4
  cmp #SW_Y
  bne lbl_537_notswitch
  lda #1
  sta gs_switch
  lda #1
  sta gs_gate
  jsr set_msg_gate
  jsr view_changed
  sec
  rts
lbl_537_notswitch:
  ; grid lookup: idx = tmp4*14+tmp3
  lda tmp4
  asl a
  sta tmp5
  asl a
  asl a          ; *8? redo below
  ; tmp5 = y*2; compute y*14 = y*8+y*4+y*2
  lda tmp4
  asl a          ; *2
  sta tmp5
  asl a          ; *4
  clc
  adc tmp5       ; *6
  asl a          ; *12
  clc
  adc tmp5       ; *14
  clc
  adc tmp3
  tax            ; idx in X (0..153)
  lda mapdata,x
  beq lbl_563_blocked   ; wall
  cmp #2
  beq lbl_563_blocked   ; pit
  clc
  rts
lbl_563_blocked:
  sec
  rts

apply_cell:
  lda tmp3
  sta gs_px
  lda tmp4
  sta gs_py
  rts

try_leap:
  lda gs_dir
  jsr step_cell2
  bcc lbl_582_ok
  lda gs_dir
  jsr step_cell
  bcc lbl_582_ok
  rts
lbl_582_ok:
  jsr apply_cell
  jsr view_changed
  rts

; ============================ DATA ============================
.segment "RODATA"
palette:
  .byte $22,$15,$14,$0F   ; bg0: black, blue-gray, teal, white
  .byte $16,$27,$18,$0F   ; bg1
  .byte $27,$16,$30,$12   ; bg2
  .byte $27,$17,$16,$0F   ; bg3
dir_dx: .byte 0,1,0,$FF
dir_dy: .byte $FF,0,1,0   ; -1,0,1,0
; map 14x11: 0 wall,1 floor,2 pit,3 gate
mapdata:
  .byte 0,0,0,0,0,0,0,0,0,0,0,0,0,0
  .byte 0,1,1,1,1,1,1,1,1,1,1,1,1,0
  .byte 0,1,1,1,1,1,1,1,1,1,1,1,1,0
  .byte 0,1,1,1,1,1,1,1,1,1,1,1,1,0
  .byte 0,1,1,1,1,1,1,1,1,1,1,1,1,0
  .byte 0,1,1,1,1,2,2,1,1,1,1,1,1,0
  .byte 0,1,1,1,3,1,1,1,1,1,1,1,1,0
  .byte 0,1,1,1,1,1,1,1,1,1,1,1,1,0
  .byte 0,1,1,1,1,1,1,1,1,1,1,1,1,0
  .byte 0,0,0,0,0,0,0,0,0,0,0,0,0,0
  .byte 0,0,0,0,0,0,0,0,0,0,0,0,0,0
; tile ids
T_FONT = 0
WALL_L = 28
WALL_M = 29
WALL_D = 30
BRICK  = 31
FLOOR_L= 32
FLOOR_M= 33
CEIL   = 35
GATE_T = 36
DOOR_T = 37
SW_T   = 38
PIT_T  = 39
DARK   = 44
; sprite tile ids (sprite table offset 4096)
S_HST_T=0
S_HST_B=1
S_HWK1_T=2
S_HWK1_B=3
S_HWK2_T=4
S_HWK2_B=5
S_BAT0 =8
S_BAT1 =9
S_WOLF0=10
S_WOLF1=11
S_MED  =12
S_BUL  =13
S_FX   =14

.segment "VECTORS"
  .addr nmi
  .addr reset
  .addr irq

.segment "CODE"
irq:
  rti

nmi:
  php
  pha
  txA
  pha
  lda #$02
  sta $4014
  pla
  tax
  pla
  plp
  rti

; ---- game_init ----
game_init:
  lda #1
  sta gs_px
  lda #1
  sta gs_py
  lda #1
  sta gs_dir
  lda #3
  sta gs_health
  lda #0
  sta gs_gate
  sta gs_switch
  sta gs_kills
  sta gs_walk
  sta gs_jumpt
  sta gs_shoott
  sta gs_inv
  sta gs_msgt
  sta gs_movecd
  sta gs_turncd
  ; enemies: 2 bats + 2 wolves
  lda #4
  sta en_n
  lda #2
  sta en_cx+0
  sta en_cx+1
  lda #3
  sta en_cx+2
  sta en_cx+3
  lda #2
  sta en_cy+0
  sta en_cy+1
  lda #7
  sta en_cy+2
  sta en_cy+3
  lda #0
  sta en_type+0
  sta en_type+1
  lda #1
  sta en_type+2
  sta en_type+3
  lda #1
  sta en_hp+0
  sta en_hp+1
  sta en_hp+2
  sta en_hp+3
  lda #1
  sta en_al+0
  sta en_al+1
  sta en_al+2
  sta en_al+3
  lda #0
  sta en_t+0
  sta en_t+1
  sta en_t+2
  sta en_t+3
  ; items: 2 medkits
  lda #2
  sta it_n
  lda #6
  sta it_x+0
  sta it_x+1
  lda #3
  sta it_y+0
  sta it_y+1
  lda #1
  sta it_on+0
  sta it_on+1
  ; bullets
  lda #0
  sta bu_n
  rts

; ---- flip_to: display nametable A (0/1) ----
flip_to:
  sta gs_disp
  asl a
  clc
  adc #$88
  sta $2000
  rts

; ---- build_screen: render text screen to nt A (rendering off) ----
; A = nt index (0/1). Uses sb_ptr to point at text.
; text layout: we draw a few centered strings using font tiles.
build_screen:
  sta sb_tgt
  asl a
  clc
  adc #$20
  sta ntb_hi
  lda #%00000000
  sta $2001
  lda ntb_hi
  sta $2006
  lda #0
  sta $2006
  ldx #0
  ldy #4
: lda #26
  sta $2007
  inx
  bne :-
  dey
  bne :-
  lda sb_tgt
  cmp #ST_TITLE
  beq bs_title
  cmp #ST_GAMEOVER
  beq bs_gameover
  cmp #ST_CLEAR
  beq bs_clear
  jmp bs_done
bs_title:
  lda #<sb_title
  sta sb_ptr
  lda #>sb_title
  sta sb_ptr+1
  lda #4
  jsr draw_str_at
  lda #<sb_sub
  sta sb_ptr
  lda #>sb_sub
  sta sb_ptr+1
  lda #8
  jsr draw_str_at
  lda #<sb_press
  sta sb_ptr
  lda #>sb_press
  sta sb_ptr+1
  lda #14
  jsr draw_str_at
  jmp bs_done
bs_gameover:
  lda #<sb_gameover
  sta sb_ptr
  lda #>sb_gameover
  sta sb_ptr+1
  lda #8
  jsr draw_str_at
  lda #<sb_retry
  sta sb_ptr
  lda #>sb_retry
  sta sb_ptr+1
  lda #14
  jsr draw_str_at
  jmp bs_done
bs_clear:
  lda #<sb_clear
  sta sb_ptr
  lda #>sb_clear
  sta sb_ptr+1
  lda #8
  jsr draw_str_at
  lda #<sb_clear2
  sta sb_ptr
  lda #>sb_clear2
  sta sb_ptr+1
  lda #14
  jsr draw_str_at
  jmp bs_done
bs_done:
  lda #$23
  sta $2006
  lda #$C0
  sta $2006
  ldx #64
: lda #%01010101
  sta $2007
  dex
  bne :-
  lda #%00011110
  sta $2001
  rts

; draw_str_at: A = row. sb_ptr = string. draws from col 2.
draw_str_at:
  sta tmp1
  lda tmp1
  and #%00000111
  asl a
  asl a
  asl a
  asl a
  asl a
  clc
  adc #2
  sta tmp3
  lda tmp1
  lsr a
  lsr a
  lsr a
  clc
  adc ntb_hi
  sta tmp4
  lda tmp4
  sta $2006
  lda tmp3
  sta $2006
  ldy #0
GLsloop:
  lda (sb_ptr),y
  beq GLsdone
  jsr char_to_font
  txa
  sta $2007
  iny
  jmp GLsloop
GLsdone:
  rts

char_to_font:
  cmp #' '
  beq GLsp
  cmp #'!'
  beq GLex
  sec
  sbc #'A'
  tax
  rts
GLsp:
  ldx #26
  rts
GLex:
  ldx #27
  rts

sb_title:  .byte "FROSTFANG",0
sb_press:  .byte "PRESS START",0
sb_sub:    .byte "THE HIDDEN GLACIER",0
sb_gameover: .byte "GAME OVER",0
sb_retry:  .byte "PRESS START",0
sb_clear:  .byte "STAGE CLEAR",0
sb_clear2: .byte "PRESS START",0

; ---- start_view: render 3D corridor view to hidden nametable ----
start_view:
  lda gs_disp
  eor #1
  asl a
  clc
  adc #$20
  sta ntb_hi
  lda ntb_hi
  sta $2006
  lda #0
  sta $2006
  ; ahead cell
  lda gs_dir
  jsr dir_delta
  lda gs_px
  clc
  adc tmp1
  sta tmp5
  lda gs_py
  clc
  adc tmp2
  sta tmp6
  ; open? tmp7 = 1 if open
  lda #1
  sta tmp7
  lda tmp5
  cmp #MAP_W
  bcs GLclosed
  lda tmp6
  cmp #MAP_H
  bcs GLclosed
  lda tmp6
  asl a
  sta tmp8
  asl a
  clc
  adc tmp8
  asl a
  clc
  adc tmp8
  clc
  adc tmp5
  tax
  lda mapdata,x
  cmp #2
  beq GLclosed
  cmp #3
  bne GLopenok
  lda gs_gate
  beq GLclosed
GLopenok:
  jmp GLhaveopen
GLclosed:
  lda #0
  sta tmp7
GLhaveopen:
  ; render rows 0..23
  lda #0
  sta vw_y
rowloop:
  lda vw_y
  cmp #7
  bcs GLnotceil
  lda #CEIL
  sta tmp1
  jmp GLrowtile
GLnotceil:
  lda vw_y
  cmp #16
  bcs GLisfloor
  ; wall band rows 7..15
  lda #WALL_M
  sta tmp1
  jmp GLrowtile
GLisfloor:
  lda #FLOOR_M
  sta tmp1
GLrowtile:
  ; tmp1 = base tile for this row; per-column variation
  sta vw_cnt        ; save row base tile
  lda #0
  sta vw_x
colloop:
  lda vw_x
  cmp #12
  bcs GLnotleft
  ; left wall: shade by distance from center
  lda vw_cnt
  cmp #CEIL
  beq GLlw
  cmp #FLOOR_M
  beq GLlw
  ; wall band: use WALL_L near edges
  lda WALL_L
  jmp GLput
GLlw:
  lda vw_cnt
  jmp GLput
GLnotleft:
  lda vw_x
  cmp #20
  bcs GLnotright
  ; center passage columns 12..19
  lda tmp7
  beq GLcwall
  lda DARK
  jmp GLput
GLcwall:
  lda WALL_D
  jmp GLput
GLnotright:
  lda vw_x
  cmp #20
  bcs GLrightside
  ; (shouldn't reach)
GLrightside:
  ; right wall
  lda vw_cnt
  cmp #WALL_M
  beq GLrw
  lda vw_cnt
  jmp GLput
GLrw:
  lda WALL_L
  jmp GLput
GLput:
  ; direction marker: bright tile at col 4+dir*8 on wall band
  sta tmp2
  lda vw_y
  cmp #7
  bcs GLnotmark1
  jmp GLdotile
GLnotmark1:
  lda vw_y
  cmp #16
  bcs GLnotmark2
  ; wall band: check marker column
  lda gs_dir
  asl a
  clc
  adc #4
  cmp vw_x
  bne GLnomark
  lda BRICK
  sta tmp2
GLnomark:
GLnotmark2:
GLdotile:
  lda tmp2
  sta $2007
  inc vw_x
  lda vw_x
  cmp #32
  bne colloop
  inc vw_y
  lda vw_y
  cmp #24
  beq GLsk4
  jmp rowloop
GLsk4:
  ; attributes for view rows: palette per 2x2 area. rows 0..23 = 6 attr rows.
  ; set all view attrs to palette 0 (we use tile colors via... actually attrs pick palette)
  ; We'll set attrs so 3D uses palette 1.
  lda ntb_hi
  clc
  adc #3
  sta $2006
  lda #$C0
  sta $2006
  ldx #48
: lda #%01010101
  sta $2007
  dex
  bne :-
  ; HUD rows 24..29 from hud_buf
  lda ntb_hi
  clc
  adc #3
  ; actually HUD attrs at same attr table; write hud tiles to nt rows 24..29
  ; set $2006 to row 24 col 0
  lda ntb_hi
  sta tmp3
  lda #24
  and #7
  asl a;asl a;asl a;asl a;asl a
  clc
  adc #0
  sta tmp4
  lda #24
  lsr a;lsr a;lsr a
  clc
  adc ntb_hi
  sta tmp3
  lda tmp3
  sta $2006
  lda tmp4
  sta $2006
  ldx #0
: lda hud_buf,x
  sta $2007
  inx
  cpx #192
  bne :-
  lda #1
  sta vw_flip
  rts

; ---- build_hud: hearts into hud_buf row0 ----
build_hud:
  ldx #0
bh_loop:
  lda #26
  sta hud_buf,x
  inx
  cpx #192
  bne bh_loop
  ldx #0
bh_h:
  cpx gs_health
  bcs bh_done
  lda #49
  sta hud_buf+1,x
  inx
  jmp bh_h
bh_done:
  rts

hud_clear_msg:
  rts
set_msg_gate:
  rts

update_enemies:
  rts
update_bullets:
  rts
update_items:
  rts
check_triggers:
  rts
spawn_bullet:
  rts

; ---- update_sprites: OAM for heroine (8x16) ----
update_sprites:
  lda #$FF
  ldx #0
us_zero:
  sta $0200,x
  inx
  bne us_zero
  lda gs_walk
  beq us_stand
  lda gs_frame
  and #1
  beq us_w1
  lda #S_HWK2_T
  jmp us_htop
us_w1:
  lda #S_HWK1_T
  jmp us_htop
us_stand:
  lda #S_HST_T
us_htop:
  sta $0201
  lda gs_walk
  beq us_sbot
  lda gs_frame
  and #1
  beq us_w1b
  lda #S_HWK2_B
  jmp us_hbot
us_w1b:
  lda #S_HWK1_B
  jmp us_hbot
us_sbot:
  lda #S_HST_B
us_hbot:
  sta $0205
  lda #140
  sta $0200
  lda #148
  sta $0204
  lda #120
  sta $0203
  sta $0207
  lda #$01
  sta $0202
  sta $0206
  rts

.segment "CHARS"
.incbin "chr.bin"
