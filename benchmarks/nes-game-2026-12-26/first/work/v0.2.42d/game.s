; ============================================================
;  FROSTBITE CAVE - snowy cave 3D game (NROM, BX3D-style)
; ============================================================
.include "data.s"

; ---- zero page ----
PX=$02 PY=$03 PDIR=$04 HEALTH=$05 STATE=$06 GATEOP=$07 NTBIT=$08
RACT=$09 RROW=$0A RVIEWL=$0B RVIEWH=$0C PENDF=$0D NMF=$0E
PADP=$0F BTNA=$10 BTNB=$11 BTNST=$12
WFRC=$13 SCD=$14 JST=$15 HCD=$16
EIDX=$1A
T1=$1B T2=$1C T3=$1D T4=$1E T5=$1F
WPL=$20 WPH=$21 PPL=$22 PPH=$23
RBASE=$24 HUDD=$25 MCNT=$26
BLACT=$27 BLX=$28 BLY=$29 BLT=$2A
MCD=$2D JTMR=$2E NEEDV=$2F
RD=$30 RM=$31 RTOP=$32 RBOT=$33 RTILE=$34 RB=$36 RCOL=$37 RBIT=$38
PALO=$3A PALOH=$3B NSPR=$3C
PTRLO=$40 PTRHI=$41
T6=$42 T7=$43 T8=$44
DX=$45 DY=$46
SCRX=$47 SCRY=$48 SIZE=$49

B_R=%10000000 B_L=%01000000 B_D=%00100000 B_U=%00010000
B_A=%00001000 B_B=%00000100 B_ST=%00000010

.macro setptr tbl
  lda RVIEWL
  asl A
  sta T1
  lda RVIEWH
  rol A
  sta T2
  lda T1
  clc
  adc #<\tbl
  sta PALO
  lda T2
  adc #>\tbl
  sta PALOH
.endmacro
.macro read16
  ldy #$00
  lda (PALO),Y
  sta T1
  iny
  lda (PALO),Y
  sta T2
.endmacro

.segment "CODE"

; ============================================================
reset:
  sei
  cld
  ldx #$40
  stx $4017
  ldx #$ff
  txs
  lda #$00
  sta $2001
  ; wait 2 vblanks
  lda NMF
  : cmp NMF
  beq :-
  lda #$00
  sta NMF
  lda NMF
  : cmp NMF
  beq :-
  lda #$00
  sta NMF
  ; clear VRAM $2000-$27FF (1024 bytes)
  lda #$20
  sta $2006
  lda #$00
  sta $2006
  ldx #$00
  :
  lda #$00
  sta $2007
  inx
  bne :-
  ; palettes
  lda #$3f
  sta $2006
  lda #$00
  sta $2006
  ldx #$00
  :
  lda PALDATA,X
  sta $2007
  inx
  cpx #$10
  bne :-
  ; title screen into $2000 (960 bytes)
  lda #$20
  sta $2006
  lda #$00
  sta $2006
  lda #<SCR_TITLE
  sta PTRLO
  lda #>SCR_TITLE
  sta PTRHI
  ldx #$03
  ldy #$00
tt1:
  lda (PTRLO),Y
  sta $2007
  iny
  bne tt1c
  inc PTRLO
  bne tt1d
  inc PTRHI
tt1d:
tt1c:
  dex
  bne tt1
  ldy #$00
tt2:
  lda (PTRLO),Y
  sta $2007
  iny
  cpy #$C0
  bne tt2
  ; state = title
  lda #$00
  sta STATE
  sta NTBIT
  ; ppuctrl: NMI on, 8x16 sprites, nametable 0
  lda #$A0
  sta $2000
  ; rendering on
  lda #$1E
  sta $2001
  ; main loop
mainloop:
  lda NMF
  beq mainloop
  lda #$00
  sta NMF
  ; HUD refresh on front table (during vblank)
  lda HUDD
  beq nohud
  lda #$00
  sta HUDD
  jsr drawhud_front
nohud:
  inc MCNT
  jsr readpad
  sta T1
  ; edges
  lda T1
  and PADP
  eor T1
  and #B_A
  sta BTNA
  lda T1
  and PADP
  eor T1
  and #B_B
  sta BTNB
  lda T1
  and PADP
  eor T1
  and #B_ST
  sta BTNST
  lda T1
  sta PADP
  ; state machine
  lda STATE
  cmp #$01
  bne st0
  jsr play_update
  jmp stend
st0:
  cmp #$00
  bne st2
  lda BTNST
  beq stend
  jsr startgame
  jmp stend
st2:
  cmp #$02
  bne st3
  lda BTNST
  beq stend
  jmp reset
st3:
  lda BTNST
  beq stend
  jmp reset
stend:
  ; render chunk into back table
  jsr rendchunk
  ; sprites
  jsr build_sprites
  jmp mainloop

; ============================================================
nmi:
  pha
  txa
  pha
  lda #$01
  sta NMF
  ; OAM DMA from $0200
  lda #$02
  sta $4014
  ; nametable flip if pending
  lda PENDF
  beq nf1
  lda #$00
  sta PENDF
  lda NTBIT
  eor #$01
  sta NTBIT
  asl A
  asl A
  clc
  adc #$A0
  sta $2000
nf1:
  pla
  tax
  pla
  rti

; ============================================================
readpad:
  lda #$1
  sta $4016
  lda #$0
  sta $4016
  ldx #$8
  lda #$0
  sta T2
rp1:
  asl T2
  lda $4016
  and #$1
  eor #$1
  clc
  adc T2
  sta T2
  dex
  bne rp1
  lda T2
  rts
; ============================================================
startgame:
  lda STARTX
  sta PX
  lda STARTY
  sta PY
  lda #$00
  sta PDIR
  lda #100
  sta HEALTH
  lda #$00
  sta GATEOP
  sta JST
  sta BLACT
  sta HCD
  sta MCD
  sta NEEDV
  ; copy entities
  lda #$00
  sta EIDX
sg1:
  lda EIDX
  cmp #NENT
  beq sg2
  lda EIDX
  asl A
  sta T1
  asl A
  asl A
  clc
  adc T1
  tax          ; T? X = EIDX*6 (dst offset)
  lda EIDX
  asl A
  clc
  adc EIDX
  tay          ; Y = EIDX*3 (src offset)
  lda ENTITIES,Y
  sta ENT,X
  lda ENTITIES+1,Y
  sta ENT+2,X
  lda ENTITIES+2,Y
  sta ENT+3,X
  lda #$00
  sta ENT+1,X
  sta ENT+4,X
  lda #$02
  sta ENT+5,X
  inc EIDX
  jmp sg1
sg2:
  lda #$01
  sta STATE
  jsr calcview
  jsr beginrender
  rts

; ============================================================
play_update:
  ; jump animation
  lda JST
  beq pj1
  dec JTMR
  bne pj1
  lda #$00
  sta JST
pj1:
  lda HCD
  beq pj2
  dec HCD
pj2:
  lda SCD
  beq pj3
  dec SCD
pj3:
  ; turning
  lda BTNA
  beq pt1
  lda PDIR
  clc
  adc #$03
  and #$03
  sta PDIR
  lda #$01
  sta NEEDV
pt1:
  lda BTNB
  beq pt2
  lda PDIR
  clc
  adc #$01
  and #$03
  sta PDIR
  lda #$01
  sta NEEDV
pt2:
  ; movement cooldown
  lda MCD
  beq pm1
  dec MCD
pm1:
  lda JST
  bne pend
  lda MCD
  bne pend
  lda PADP
  and #B_U
  beq pd1
  jsr try_move_fwd
  lda #$08
  sta MCD
  jmp pend
pd1:
  lda PADP
  and #B_D
  beq pend
  jsr try_move_bwd
  lda #$08
  sta MCD
  jmp pend
pend:
  ; A = jump
  lda BTNA
  beq pj4
  jsr do_jump
pj4:
  ; B = shoot / switch
  lda BTNB
  beq pend2
  jsr do_b
pend2:
  jsr update_enemies
  jsr update_bullet
  ; re-render if needed
  lda NEEDV
  beq pend3
  lda RACT
  bne pend3
  lda #$00
  sta NEEDV
  jsr calcview
  jsr beginrender
pend3:
  rts

; ---- cell helpers ----
; cellcode: index in T3(lo)/T4(hi) -> A = code
cellcode_T3T4:
  lda T4
  asl A
  sta T1
  asl A
  asl A
  clc
  adc T1
  clc
  adc T1
  clc
  adc T3
  tay
  lda CELLMAP,Y
  rts

target_cell:            ; 1 ahead -> T3/T4, A=code
  lda PX
  sta T3
  lda PY
  sta T4
  lda PDIR
  asl A
  tay
  lda DIRVX,Y
  clc
  adc T3
  sta T3
  lda DIRVY,Y
  clc
  adc T4
  sta T4
  jsr cellcode_T3T4
  rts

target_cell2:           ; 2 ahead -> T3/T4, A=code
  lda PX
  sta T3
  lda PY
  sta T4
  lda PDIR
  asl A
  tay
  lda DIRVX,Y
  asl A
  asl A
  clc
  adc T3
  sta T3
  lda DIRVY,Y
  asl A
  asl A
  clc
  adc T4
  sta T4
  jsr cellcode_T3T4
  rts

target_cell_bwd:        ; 1 behind -> T3/T4, A=code
  lda PX
  sta T3
  lda PY
  sta T4
  lda PDIR
  asl A
  tay
  lda DIRVX,Y
  eor #$FF
  clc
  adc #$01
  clc
  adc T3
  sta T3
  lda DIRVY,Y
  eor #$FF
  clc
  adc #$01
  clc
  adc T4
  sta T4
  jsr cellcode_T3T4
  rts

try_move_fwd:
  jsr target_cell
  cmp #$01
  bcs tms
  cmp #$06
  beq tmp
  lda T3
  sta PX
  lda T4
  sta PY
  lda #$01
  sta NEEDV
  jsr check_exit
  rts
tmp:
  jsr damage
  rts
tms:
  rts

try_move_bwd:
  jsr target_cell_bwd
  cmp #$01
  bcs tms
  cmp #$06
  beq tmp
  lda T3
  sta PX
  lda T4
  sta PY
  lda #$01
  sta NEEDV
  rts

do_jump:
  jsr target_cell
  cmp #$06
  bne dj1
  jsr target_cell2
  cmp #$01
  bcs djbl
  cmp #$06
  beq djbl
  lda T3
  sta PX
  lda T4
  sta PY
  jmp djgo
dj1:
  cmp #$01
  bcs djbl
  lda T3
  sta PX
  lda T4
  sta PY
djgo:
  lda #$01
  sta JST
  lda #$08
  sta JTMR
  lda #$01
  sta NEEDV
  jsr check_exit
  rts
djbl:
  rts

check_exit:
  lda PX
  sta T3
  lda PY
  sta T4
  jsr cellcode_T3T4
  cmp #$04
  bne ce1
  lda #$02
  sta STATE
  jsr renderscreen
ce1:
  rts

do_b:
  ; switch?
  jsr target_cell
  cmp #$05
  bne dbs
  lda GATEOP
  bne dbs
  lda #$01
  sta GATEOP
  lda #$01
  sta NEEDV
  rts
dbs:
  lda SCD
  bne dbs1
  lda #$01
  sta BLACT
  lda PX
  sta BLX
  lda PY
  sta BLY
  lda #$08
  sta BLT
  lda PDIR
  sta T1
  ; bullet moves 1 cell per 3 frames: use BLT&3
dbs1:
  rts

damage:
  lda HCD
  bne damdone
  sec
  lda HEALTH
  sbc #15
  bpl dam1
  lda #$00
dam1:
  sta HEALTH
  lda #$01
  sta HUDD
  lda #$18
  sta HCD
  lda HEALTH
  bne damdone
  lda #$03
  sta STATE
  jsr renderscreen
damdone:
  rts

; ============================================================
; enemies
update_enemies:
  lda #$00
  sta EIDX
ue1:
  lda EIDX
  cmp #NENT
  beq ued
  lda EIDX
  asl A
  sta T1
  asl A
  asl A
  clc
  adc T1
  tax
  lda ENT+1,X
  bne unx
  lda ENT,X
  cmp #$02
  beq umed
  ; dx=PX-ex dy=PY-ey
  lda PX
  sec
  sbc ENT+2,X
  sta DX
  lda PY
  sec
  sbc ENT+3,X
  sta DY
  lda DX
  bpl u1
  eor #$FF
  clc
  adc #$01
u1:
  sta T2
  lda DY
  bpl u2
  eor #$FF
  clc
  adc #$01
u2:
  sta T3
  lda T2
  clc
  adc T3
  cmp #$08
  bcs unx
  cmp #$02
  bcs umove
  ; contact damage
  lda ENT,X
  cmp #$01
  bne ud4
  sec
  lda HEALTH
  sbc #$08
  jmp udstore
ud4:
  sec
  lda HEALTH
  sbc #$04
udstore:
  bpl ud1
  lda #$00
ud1:
  sta HEALTH
  lda #$01
  sta HUDD
  lda #$18
  sta HCD
  lda HEALTH
  bne umove
  lda #$03
  sta STATE
  jsr renderscreen
  jmp ued
umove:
  lda ENT,X
  cmp #$01
  bne ubat
  lda MCNT
  and #$03
  bne unx
  jmp ugo
ubat:
  lda MCNT
  and #$07
  bne unx
ugo:
  ; greedy step toward player, avoid solid+pit
  lda T2
  cmp T3
  bcs ugx
  ; move in y
  lda ENT+2,X
  sta T3
  lda DY
  beq unx
  bpl uyp
  lda ENT+3,X
  sec
  sbc #$01
  sta T4
  jmp uchk
uyp:
  lda ENT+3,X
  clc
  adc #$01
  sta T4
  jmp uchk
ugx:
  lda ENT+3,X
  sta T4
  lda DX
  beq unx
  bpl uxp
  lda ENT+2,X
  sec
  sbc #$01
  sta T3
  jmp uchk
uxp:
  lda ENT+2,X
  clc
  adc #$01
  sta T3
uchk:
  jsr cellcode_T3T4
  cmp #$01
  bcs unx
  cmp #$06
  beq unx
  lda T3
  sta ENT+2,X
  lda T4
  sta ENT+3,X
unx:
  inc EIDX
  jmp ue1
ued:
  rts

umed:
  ; medkit pickup
  lda PX
  cmp ENT+2,X
  bne unx
  lda PY
  cmp ENT+3,X
  bne unx
  lda #$01
  sta ENT+1,X
  clc
  lda HEALTH
  adc #$25
  bpl um2
  lda #100
um2:
  sta HEALTH
  lda #$01
  sta HUDD
  jmp unx

; ============================================================
update_bullet:
  lda BLACT
  beq ubd
  dec BLT
  bne ub1
  lda #$00
  sta BLACT
  jmp ubd
ub1:
  ; move 1 cell forward
  lda PDIR
  tay
  lda BLX
  clc
  adc DIRVX,Y
  sta BLX
  lda BLY
  clc
  adc DIRVY,Y
  sta BLY
  ; collision with enemies
  lda #$00
  sta EIDX
ub2:
  lda EIDX
  cmp #NENT
  beq ubd
  lda EIDX
  asl A
  sta T1
  asl A
  asl A
  clc
  adc T1
  tax
  lda ENT+1,X
  bne ubnx
  lda ENT,X
  cmp #$02
  beq ubnx
  lda BLX
  cmp ENT+2,X
  bne ubnx
  lda BLY
  cmp ENT+3,X
  bne ubnx
  lda #$01
  sta ENT+1,X
  lda #$00
  sta BLACT
  jmp ubd
ubnx:
  inc EIDX
  jmp ub2
ubd:
  rts

; ============================================================
; rendering
calcview:
  lda PY
  asl A
  sta T1
  asl A
  sta T2
  asl A
  clc
  adc T2
  clc
  adc T1
  clc
  adc PX
  sta T1
  lda T1
  asl A
  asl A
  sta RVIEWL
  lda T1
  lsr A
  lsr A
  lsr A
  lsr A
  lsr A
  lsr A
  sta RVIEWH
  lda RVIEWL
  clc
  adc PDIR
  sta RVIEWL
  bcc cv1
  inc RVIEWH
cv1:
  rts

beginrender:
  lda NTBIT
  eor #$01
  asl A
  asl A
  clc
  adc #$20
  sta RBASE
  lda GATEOP
  beq bvr
  setptr GATEPTR
  read16
  lda T2
  bne bva
  lda T1
  bne bva
  jmp bvr
bva:
  lda T1
  clc
  adc #<GATEDATA
  sta WPL
  lda T2
  adc #>GATEDATA
  sta WPH
  lda WPL
  clc
  adc #$20
  sta PPL
  lda WPH
  adc #$00
  sta PPH
  rts
bvr:
  setptr VDESC
  read16
  lda T1
  clc
  adc #<VIEWWALL
  sta WPL
  lda T2
  adc #>VIEWWALL
  sta WPH
  setptr PITPTR
  read16
  lda T1
  ora T2
  bne bvp
  lda #$00
  sta PPL
  sta PPH
  rts
bvp:
  lda T1
  clc
  adc #<PITDATA
  sta PPL
  lda T2
  adc #>PITDATA
  sta PPH
  rts

rendchunk:
  lda RACT
  bne rc0
  ; not active: check if a new render was requested
  rts
rc0:
  ldx #$06
rc1:
  lda RROW
  cmp #$1E
  bcs rc2
  jsr render_one_row
  inc RROW
  dex
  bne rc1
rc2:
  lda RROW
  cmp #$1E
  bcc rc3
  lda #$00
  sta RACT
  lda #$01
  sta PENDF
  rts
rc3:
  rts

set_row_addr:
  lda RROW
  lsr A
  lsr A
  lsr A
  clc
  adc RBASE
  sta $2006
  lda RROW
  and #$07
  asl A
  asl A
  asl A
  asl A
  asl A
  sta $2006
  rts

render_one_row:
  lda RROW
  cmp #$1C
  bcs rr_hud
  jsr set_row_addr
  lda #$00
  sta RCOL
r1:
  ldy RCOL
  lda (WPL),Y
  sta RB
  and #$0F
  sta RD
  lda RB
  lsr A
  lsr A
  lsr A
  lsr A
  and #$07
  sta RM
  ldx RD
  lda WTAB,X
  sta RTOP
  lda WBOTTAB,X
  sta RBOT
  lda RROW
  cmp RTOP
  bcc rfl
  cmp RBOT
  bcs rfl
  ; wall
  ldx RD
  lda DSHADE,X
  clc
  adc RM
  asl A
  asl A
  clc
  adc WALL0
  sta RTILE
  jmp rst
rfl:
  lda RROW
  cmp #$10
  bcc rceil
  ; floor
  ldx RROW
  lda FLOORSH,X
  clc
  adc FLOOR0
  sta RTILE
  lda PPL
  bne rpit
  jmp rst
rpit:
  lda RROW
  sec
  sbc #$0F
  sta RBIT
  lda RCOL
  asl A
  clc
  adc PPL
  sta PALO
  lda PPH
  adc #$00
  sta PALOH
  lda RBIT
  lsr A
  lsr A
  lsr A
  tay
  lda (PALO),Y
  sta T1
  lda RBIT
  and #$7
  tax
  lda BITMASK,X
  and T1
  bne rpitset
  jmp rst
rpitset:
  lda PIT_T
  jmp rst
rceil:
  ldx RROW
  lda CEILSH,X
  clc
  adc CEIL0
  sta RTILE
rst:
  lda RTILE
  sta $2007
  inc RCOL
  lda RCOL
  cmp #$20
  bne r1
  rts
rr_hud:
  jsr set_row_addr
  lda RROW
  cmp #$1C
  beq rrh28
  ldx #$00
rrsol:
  lda SOLID
  sta $2007
  inx
  cpx #$20
  bne rrsol
  rts
rrh28:
  jmp hud_bar_row

hud_bar_row:
  ldx #$00
hbr:
  cpx #$01
  beq hbr_heart
  cpx #$12
  bcs hbr_solid
  cpx #$02
  bcc hbr_solid
  txa
  sec
  sbc #$02
  sta T1
  ldy HEALTH
  lda BARSEG,Y
  sta T2
  lda T1
  cmp T2
  bcc hbr_full
  lda BAR_EMPTY
  jmp hbr_store
hbr_full:
  lda BAR_FULL
  jmp hbr_store
hbr_heart:
  lda HEART
  jmp hbr_store
hbr_solid:
  lda SOLID
hbr_store:
  sta $2007
  inx
  cpx #$20
  bne hbr
  rts

drawhud_front:
  lda NTBIT
  asl A
  asl A
  clc
  adc #$20
  sta T1
  lda T1
  clc
  adc #$03
  sta $2006
  lda #$80
  sta $2006
  jsr hud_bar_row
  lda T1
  clc
  adc #$03
  sta $2006
  lda #$A0
  sta $2006
  ldx #$00
dhf2:
  lda SOLID
  sta $2007
  inx
  cpx #$20
  bne dhf2
  rts

; ============================================================
; projection: DX,DY signed -> SCRX,SIZE,T8=forward-1; carry=0 visible
proj:
  lda PDIR
  cmp #$01
  bne pjE
  lda DX
  sta T4
  lda DY
  sta T5
  jmp pjcont
pjE:
  cmp #$02
  bne pjW
  lda DY
  sta T4
  lda DX
  eor #$FF
  clc
  adc #$01
  sta T5
  jmp pjcont
pjW:
  cmp #$00
  bne pjW2
  lda DY
  eor #$FF
  clc
  adc #$01
  sta T4
  lda DX
  sta T5
  jmp pjcont
pjW2:
  lda DX
  eor #$FF
  clc
  adc #$01
  sta T4
  lda DY
  eor #$FF
  clc
  adc #$01
  sta T5
pjcont:
  lda T4
  cmp #$01
  bcc pjskip
  cmp #$10
  bcs pjskip
  lda T4
  sec
  sbc #$01
  sta T8
  lda T5
  clc
  adc #$0D
  sta T7
  lda T7
  asl A
  asl A
  asl A
  asl A
  sta T6
  lda T7
  lsr A
  lsr A
  lsr A
  lsr A
  sta T3
  lda T6
  clc
  adc T8
  bcc pji1
  inc T3
pji1:
  clc
  adc #<PROJTBL
  sta PALO
  lda T3
  adc #>PROJTBL
  sta PALOH
  ldy #$00
  lda (PALO),Y
  clc
  adc #$80
  sta SCRX
  lda T4
  cmp #$02
  bcc pjs2
  cmp #$04
  bcc pjs1
  lda #$00
  jmp pjsdone
pjs2:
  lda #$02
  jmp pjsdone
pjs1:
  lda #$01
pjsdone:
  sta SIZE
  clc
  rts
pjskip:
  sec
  rts

; clamp SCRX to 0..248
clampx:
  lda SCRX
  cmp #$F9
  bcc cx1
  lda #$F8
cx1:
  rts
