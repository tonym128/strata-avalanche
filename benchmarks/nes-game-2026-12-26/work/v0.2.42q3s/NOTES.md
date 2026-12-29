# FROSTFANG — a 3D cave adventure for NES (BX3D-style pre-rendered views)

## Plan
- NROM (mapper 0): 32KB PRG, 8KB CHR (256 tiles).
- Game: "VERA FROST — THE HIDDEN GLACIER". Third-person 4-direction grid view.
- PC (gen.py) pre-renders a ray-cast view for every (cell, direction) of the map grid,
  dedupes, RLE-compresses (count,tile) pairs of 768 tile ids (32x24 viewport).
  HUD occupies bottom 6 rows (32x6). Attribute palettes derived from tile-id ranges
  (font 0-27, 3D tiles 28-67, HUD 68-71), so NES expands attrs from tile ids.
- Back-buffer swap: two nametables $2000/$2400; write hidden one over frames in NMI,
  flip $2000 bit0. HUD buffer in RAM (192 bytes) written each view change.
- CHR layout: 0-27 font (A-Z,space,!), 28-67 3D tiles, 68-71 HUD, 72+ sprites:
  heroine 5 frames x16 (72-151), bat 2 small + 2x16 (152-187), wolf same (188-223),
  medkit 16 (224-239), bullet 1 (240), fx 8 (241-248).
- Controls: up/down walk, left/right turn (instant 90deg), A jump, B shoot.
- Map: corridors, hall, pit (jump over), switch wall cell S -> opens gate G,
  exit door D (walk into it while facing = STAGE CLEAR), medkits, bat+wolf spawns.
- States: TITLE, PLAY, GAMEOVER, CLEAR.

## Build
make (runs gen.py -> gamedata.bin, chr.bin; then ca65/ld65).

## Status
- [x] start kit works
- [x] gen.py painter + assets (gamedata.bin, chr_bg.bin)
- [x] main.s engine (loop, input, 3D view select, heroine, enemies, items, switch/gate, exit, HUD, states)
- [x] fixed: VECTORS order (NMI/RESET swapped -> blank screen), sb_ptr moved to ZEROPAGE (indirect-Y needs ZP)
- [ ] asset linking: CHR incbin added but sprites.py asserts (incomplete); gamedata.bin not yet linked into PRG
- [ ] on-screen picture not yet correct (gray/blank) — engine runs, assets unfinished

## Known issues at delivery
- The ROM builds and the engine loop runs (view changes as she walks), but the
  pre-rendered CHR/gamedata are not correctly linked yet, so the picture is wrong.
- sprites.py has an unfinished assertion; gen.py output layout vs main.s tile indices
  need reconciling.