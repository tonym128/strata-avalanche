# Project notes — "FROSTBOUND: Vault of the White Peaks" (NES 3D adventure)

Heroine: **Mira Frost**. Stage 1: snowy mountain cave, reach the exit door.

## Architecture (BX3D-inspired, pre-rendered views)
- Map = grid of cells. PC-side Python raycaster renders 256x240 views for
  4 directions x 4 sub-positions per cell = 16 views, plus gate-open variants,
  plus title / stage-clear / game-over screens.
- Views stored RLE-compressed (runs of identical tile indices) in PRG.
  NMI copies ~250 bytes/frame into the *hidden* nametable, then flips $2000
  in vblank -> no flicker.
- Tile library (max 256 tiles, NROM 8KB CHR): bg tiles deduped globally,
  sprites at fixed indices >= 128.
- 4 bg palettes, attribute table per view (majority palette per 2x2 block).
- Sprites: 8x16, heroine fixed size (camera behind her), enemies at 3 sizes
  (16x16 / 12x12 / 8x8 art padded to 16x16), projected with fixed-point math.
- NROM mapper 0, 32KB PRG + 8KB CHR. cc65 for C code, ca65 for crt0.

## Memory map
- $0010-$002F zero page vars
- $0200-$02FF OAM DMA buffer
- $0300+ game state, $0100-$01FF stack (cc65 default SP=$01FF)

## Map (16x12), legend: # rock, . floor, S switch, G gate, _ pit, D exit door
```
################
################
########...S.###
########.....###
########..######
########..######
#######....#####
#######....G._.#
#######....#..##
#..........##..#D
#..........##..##
################
```
Areas (12+): 1 entrance corridor, 2 long corridor, 3 great hall, 4 north
corridor, 5 switch room, 6 gate passage, 7 east corridor, 8 spike pit (jump),
9 exit chamber, 10 exit door alcove, 11-12 side alcoves.
Start: (2,10) facing east. Switch S at (11,2). Gate (11,7). Pit (13,7).
Exit D at (15,9); reaching (14,9) = STAGE CLEAR.

## Status
- [ ] render.py (raycaster + tiles + views)
- [ ] crt0.s + cfg
- [ ] game.c
- [ ] build + test

## Done
(none yet)

## Next
Write render.py.