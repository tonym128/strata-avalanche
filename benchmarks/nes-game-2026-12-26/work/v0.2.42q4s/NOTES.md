# NOTES — FROSTBOUND (NES, BX3D style)

## Goal
Third-person 3D cave adventure (Tomb Raider 1996 style) for the NES using the
BX3D pre-rendered-view technique. Heroine: Nadia Frost. Stage 1: snowy cave,
reach the exit door.

## Time-boxed outcome (honest)
- `game.nes` = the **BX3D 3D viewer** (built from `g3.s` + `gen.py`'s `chr.bin`).
  Displays the pre-rendered title + cave views; START begins, RIGHT/LEFT cycle
  camera views. **3D structure correct and coherent** (walls/floor/ceiling/depth
  change per view). Runs full speed, no garbage. Shipped. Limitation: renders in
  **grayscale** (safe fallback palette; the colour fix is to use exact 2C02 RGBs
  — see Next steps). Reproducible via `make`.
- `gen.py` = the **complete PC-side 3D asset pipeline**. WORKING. Renders the
  whole stage: 17x13 map, 13 areas, 482 pre-rendered views (cell x 4 dirs x
  gate state), shared 256-tile library, RLE CHR banks, sprites, title / GAME
  OVER / STAGE CLEAR screens, and a nametable export (`ntsel.bin`).
- `g3.s`/`g3.nes` = minimal NROM viewer for `ntsel.bin`. RUNS; **3D structure
  is correct** (walls/floor/depth change per view — see exp_title.png,
  exp_view.png). Defect: NES palette colour mapping is off (some indices render
  pink), so it is NOT shipped as game.nes.
- NOT finished: full NES runtime (CHR bank switching for 482 views, heroine
  sprite overlay, cell movement, health, enemies, switch/gate, exit).

## Memory map / technique
- NROM: 32 KB PRG, 8 KB CHR. No banking in the shipped ROM.
- BX3D: PC renders each camera view; NES stores a tile map per view and picks
  the one matching hero cell + camera direction. Hero = sprite scaled by
  distance (not yet wired).
- Each view = 960 tile-index bytes (30x32) + 64 attribute bytes = 1024 bytes,
  referencing the shared 256-tile CHR library. NT0 = $2000-$23FF is exactly
  1024 contiguous bytes (tiles+attrs), so one view = one contiguous NT write.
- Viewer writes a view to VRAM with rendering OFF (safe), then turns rendering
  on. (Bug fixed: %00011100 left BG on; must use $00 for true off.)

## gen.py pipeline
- render_view(cx,cy,d,gate): ray-cast/paint the cave from a cell+direction.
- quantize2(img): dither, pick best of 4 palettes per 16x16 area, merge tiles
  into TILELIB (<=256), return (tiles[30,32], attrs[8,8]).
- Outputs: views.bin (RLE CHR banks), viewtab/gatetab/spectab (index tables),
  chr.bin (TILELIB + sprites), ntsel.bin (9 selected nametables), meta.json.

## Map (Stage 1)
start room (2,2) -> spike-pit corridor (jump gap at 6,2) -> great hall
(8..14,1..5, bats) -> switch pad (10,8) opens gate (4,15) -> exit corridor ->
EXIT (15,5) = STAGE CLEAR. Side: west/mid/east corridors, south room (medkit
1,11, wolves), SE room (medkit 14,10, wolves).

## Controls (full-game design)
up/down walk, left/right turn, A jump, B shoot, START begin.
Viewer demo: START begin, RIGHT/LEFT cycle views.

## Build
make                 -> game.nes (base)
python3 gen.py       -> all 3D assets
ca65 g3.s -o g3.o && ld65 -C game.cfg -o g3.nes g3.o   -> viewer demo
python3 /kit/nesrun.py game.nes "60 10:start"

## Next steps (if time resumed)
1. Fix NES palette: use the real 2C02 master-palette RGBs for the nearest-colour
   match so gen.py PALS map correctly (remove the pink).
2. Add CHR bank switching (UNROM/MMC3) to reach all 482 views; keep a small
   nametable cache per direction.
3. Wire heroine sprite (8x16, scaled by distance), pad-driven cell movement,
   health bar, medkits, bats/wolves, switch/gate, exit door.