# KIRA AND THE FROST CAVE — NES 3D adventure (Tomb Raider style)

## Approach (FINAL)
- NROM (32KB PRG, 8KB CHR), no bankswitching. ca65 asm + python CHR gen (gen_chr.py).
- Cell-based dungeon-crawler movement. View = pseudo-3D corridor rendered DIRECTLY into
  the HIDDEN nametable during vblank (no RAM nametable buffer -> saves 1KB).
  Double buffer: render into NT1 ($2400/$27C0) then flip $2000; alternate.
- Renderer: per screen tile (tx,ty), iterate depth d=1..DMAX near->far; first depth whose
  cross-section rect R(d) contains the tile wins:
    hw(d)=16/d, hh(d)=13/d, rect = [16-hw,16+hw-1] x [H-hh, H+hh-1], H=12 (horizon row).
    cell at depth d = map[px+fx*d, py+fy*d] (fx,fy forward unit vec).
    if cell==WALL: fill R(d) with wall tile (palette by depth band).
    if cell==PIT:  draw dark pit rect on lower part of R(d).
    if cell==SWITCH/GATE/EXIT: draw special tile (gold/red) in R(d).
    side walls: if cell left/right of depth-d cell is wall, draw wall strip at rect edges.
  Beyond DMAX (all open): draw far fog wall (dark) so screen is never garbage.
- Shading: 4 BG palettes. pal0 near/bright, pal1 mid, pal2 far/dark, pal3 special.
  Attribute table: written per 16x16 region from depth band (fixed radial-ish pattern
  computed with the scene).
- Heroine: 8x16 rear-view sprite, frames stand/walk1-3/jump/shoot (sprites.inc).
- Enemies: bat + wolf, sizes s/m/l (8x16 pairs). Grow as they approach (f=distance).
  Greedy step toward player; attack same cell. B=shoot hits enemy f<=2,|s|<=1.
- HP 6 hearts (sprites). Medkits +2. Pit fall -1. Enemy hit -1. Game over / STAGE CLEAR.

## Render pipeline (incremental, flicker-free)
- On cell change / turn / gate open: set render_req.
- NMI: if render_req, render ~3 rows (96 tiles) into hidden NT + attrs, advance cursor.
  When done, set flip flag; next NMI flips $2000 (and $2005 x2), swaps nt_vis.
- Main loop: pad, heroine anim, enemies, items, shooting, HUD hearts (sprites) every frame.

## Memory map (ZP $00-$FF; OAM $0200; RAM $0300-$07FF)
mapbuf $0300 (234B byte/cell). colcache etc small. See main.s labels.
Cell codes: C_WALL=0 C_FLOOR=1 C_PIT=2 C_SWITCH=3 C_GATE=4 C_EXIT=5

## Status
- [x] kit builds/runs, palette calibration done earlier
- [x] chr art (gen_chr.py): bg tiles 0-12 + font + sprite pairs -> chr.bin, sprites.inc
- [ ] main.s engine rewrite (IN PROGRESS)
- [ ] title, walk/turn, enemies, items, switch/gate, exit, HUD, gameover/clear

## Controls
Up/Down walk fwd/back, Left/Right turn, A jump (A+dir leaps 1-cell pits), B shoot,
Start begin/restart.

## Map (genmap.py, 18x13) — 12 areas
1 Entrance(1-3,9-11) start(2,10); 2 Snowy Passage y10 x4-8; 3 First Bend(9-10,9-11);
4 Crystal Corridor x9 y1-8; 7 Bat Nest(4-6,6-8); 6 Great Hall(10-14,5-8);
8 Switch Room(11-12,2-3) switch(11,2); 9 Wolf Den(13-16,2-4); 11 Exit Gallery(1-7,1);
12 West Alcove(1-2,4-6); 10 Iron Gate(8,1); exit door D(1,1); spike pit P(9,3).
Gate(8,1) is the ONLY gallery<->spine link; switch(11,2) opens it. Pit(9,3) must be jumped.