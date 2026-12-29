# AYA: WHITE PEAK CAVES — NES 3D adventure (BX3D-style pre-rendered views)

## Plan
- NROM (mapper 0): 32KB PRG + 8KB CHR (256 tiles shared by everything).
- Python (assets.py) ray-casts each map cell x 4 directions, dedups views by a key,
  quantizes to 4 palettes, builds a <=256 tile library, RLE-compresses name tables.
- NES: streams RLE view data into hidden nametable during vblank, flips $2000.
- Heroine + enemies are OAM sprites, pre-rendered at several sizes in CHR.
- States: TITLE -> PLAY -> (GAMEOVER | CLEAR).

## Memory map (PRG)
- $8000 reset code, vectors at $FFFA.
- See main.s comments for RAM map.

## Status
- [x] start kit builds & runs
- [ ] assets.py renderer
- [ ] main.s game