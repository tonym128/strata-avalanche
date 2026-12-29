# FROSTBOUND — NES 3D adventure (BX3D-inspired)

## Game
Third-person cave adventure. Heroine: **Yuki**, a mountain rescue climber. Stage 1: snowy
mountain cave, reach the exit door. Style: pre-rendered 3D views (BX3D-like), sprite heroine.

## Stage plan
- Stage 1 (now): title screen (3+ colours) + START -> simple play picture, state byte $F1,
  frame counter $F0 in NMI always.
- Later: map/raycaster pre-render, heroine sprite+animation, enemies, health, gate, exit.

## Memory map (zero page, checks read these)
- $F0 frame counter (NMI inc, every state)
- $F1 state: 0 title, 1 play, 2 game over, 3 stage clear
- $F2/$F3 heroine cell x,y   $F4 dir 0-3   $F5 health   $F6 enemies alive   $F7 gate open
- $0200-$02FF sprite RAM (OAM)
- ZP vars: pad, ppuctrl (shadow of $2000)

## CHR / screens
- chr.py draws both screens as 256x240 colour-index arrays (indices 0-3), dedupes 8x8 tiles
  into pattern table 0, writes chr.bin + title.nt/title.at + play.nt/play.at.
- Title uses palette 0: 0=$0F black, 1=$12 dark blue, 2=$2C pale blue, 3=$30 white.
- Play uses palette 1: 0=$0F black, 1=$11 grey, 2=$2C pale blue (sky), 3=$30 white (snow).
- Palette 2/3 = copies of 0/1 so sprite mirrors $3F10/$3F14/$3F18/$3F1C always match.
- Name table $2000 = title, $2400 = play; switch by setting bit 3 of $2000 in NMI (vblank).

## Done
- (nothing yet)

## Next
- Stage 2: 3D view engine.