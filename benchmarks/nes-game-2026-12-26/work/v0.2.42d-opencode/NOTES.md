# FROSTBOUND — build notes (kept updated)

Goal: complete first stage of a TR1996-style third-person 3D cave game for NES
(NROM 32K PRG + 8K CHR, no mapper), per /kit/BRIEF.md.

## Architecture (decided)
- NROM mapper, single 8K CHR (<=256 tiles shared bg+sprite), 32K PRG.
- Pre-rendered views: one 32x30 name table per (map cell, direction 0..3),
  rendered by a Python per-tile raycaster; gate-open variants where visible.
- Views stored RLE-compressed in PRG; NES decodes into the hidden nametable
  (~$2000/$2400 double buffer) over several vblanks, flips $2000 in vblank.
- Attribute palettes per 4x4-tile quadrant: P0 rock, P1 ice/snow, P2 chasm,
  P3 accent (switch/exit/HUD band). Tile pixel values 1..3 index quadrant palette.
- Layout: name rows 0..3 = HUD band (row0: hearts+bar+area name; rows1..3 blank),
  rows 4..29 = 3D view (26 rows). Attribute row 0 = accent palette.
- Game logic in cc65 C89 (no stdio/heap), direct PPU access, own cfg.
- Heroine: fixed 8x16 back-view sprite bottom-center (stand/walk/jump/shoot).
- Enemies: 2 size bands (8x8 far / 8x16 near) faking growth; bats + wolves.
- Shooting: hit-scan with muzzle flash. Medkits: projected sprites + pickup.
- Movement: cell-to-cell; jump (A) hops pit cells; walking into pit = damage
  + knockback to previous cell.
- NMI: cc65 lib NMI at $8035 touches $2006/$2005 each frame; strategy TBD
  (override vectors vs. tolerate + re-set $2006 before write bursts).
  OAM DMA done from main loop in vblank from a page-aligned RAM buffer.

## Files
- rb_data.py    map, palettes, tile art, font (5x7), tile registry
- rb_sprites.py sprite pixel art (heroine, bats, wolves, medkit, flash)
- render.py     raycaster + RLE packer + emitters (views.c, chr.bin, previews)
- mkmap.py      map builder + connectivity checker (iterating map design)
- checkmap.py   connectivity/open-cell checker for rb_data MAP
- game.c/h      (todo) game logic
- game.cfg      (todo) NROM linker config (copy of tested /tmp/opencode/t)
- Makefile      (todo) build everything

## Map design target
~40-45 open cells (46KB of views was too big; budget ~20KB for views),
>=12 named areas, one pit to jump, switch+gate, exit door, 2 medkits,
wolf/bat spawns, fully connected with gate open; gate closed must not
soft-lock (switch reachable before gate).

## Status log
- [x] Toolchain validated: cc65 2.18 C NROM test ROM runs (screen render,
      main() executes, iNES header auto-written).
- [x] Lib NMI disassembled: vectors NMI/IRQ=$8035 RESET=$805C; NMI sets $70=1,
      jsr $830a (conditional $0200-region upload), writes $2006=$2000/$2005=0.
- [x] rb_data/rb_sprites/render.py written; first full render works
      (389 views, 46KB RLE — too big) -> map redesign in progress.
- [x] PIL default font unusable -> hand-encoded 5x7 font glyphs.
- [ ] mkmap.py map iteration (target <=45 open cells, 12 areas, connected).
- [ ] render.py: blank rows must use 'void' tile (currently tile 0 = wall00!),
      dedupe identical views, emit area-name table, fit <= ~20KB.
- [ ] game.c: states TITLE/PLAY/GAMEOVER/CLEAR, movement, view writer,
      OAM engine, enemies, health/HUD, switch/gate, exit.
- [ ] Build + nesrun.py playtest + screenshots (no garbage check).
- [ ] README.md, Makefile, final clean build.

## Pitfalls found
- cc65 C is C89: declare vars at block top.
- Link needs FEATURES CONDES block in cfg (else __CONSTRUCTOR_TABLE__ error);
  default `-t nes` cfg unusable (RAM at $6000, _write unresolved).
- $0200-$02FF is hardware OAM; cc65 runtime may treat $0200 region as write
  buffer — gate lib upload ($73=0?) and verify sprite DMA early.
- Runtime low-RAM vars: $6B/$6C/$70/$72/$73 used by lib; ZP alloc starts $0002.
- RLE runs must be capped at 255.
- tiles value 0 must stay "void/black" tile; pixel 0 = palette color 0 (black).