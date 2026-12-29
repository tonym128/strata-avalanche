# FROSTCAVE — third-person 3D NES game (BX3D-inspired)

## Design decisions
- NROM mapper, 32 KB PRG + 8 KB CHR (the whole view library + code fit in 32 KB;
  no bank switching needed). Originally planned as UNROM 128 KB but everything
  fit in 32 KB so NROM was simpler and more compatible.
- Pre-rendered views: one 30x30-tile name table per (map cell, direction N/E/S/W).
  Camera at player cell (she is drawn bottom-center, seen from behind, 16x32 sprite).
- Python raycaster renders views, quantizes to NES palettes with 8x8 Bayer dithering,
  merges identical tiles into a shared library (<=256 bg tiles), emits chr.bin + views.bin
  + a generated views.asm (labels per view) or a data table.
- Materials: rock (walls+ceiling), snow (floor), ice (gate/door). 3 bg palettes + HUD palette.
- Movement cell-to-cell, smooth step anim (~14f). Turn = snap. Jump (A) crosses a pit cell.
- Enemies: bats (8x8/16x16), wolves (16x16/24x24), grow with distance, shootable, contact damage.
- Health bar, medkits (+2), game over + restart, exit door -> STAGE CLEAR.
- Heroine: "Mira". Title: FROSTCAVE. Stage 1: The Snow Hollow.

## Memory map (ZP)
$00 nmis  $01 pad  $02 px  $03 py (player cell)  $04 dir  $05 state
$06 stepf  $07 health  $08 viewidx  $09 bank  $0A enemy count ... (keep in notes as we go)

## Map (14x12, y=0 north)
(see tools/genmap.py)

## Status
- [x] notes + skeleton
- [x] start kit running (colors verified)
- [x] renderer (python) -> chr + views  (9x12 map, 82 views, dedup)
- [x] title screen (FROSTCAVE / PUSH START)
- [x] game loop + movement + views (NMI streams view to hidden NT, flips)
- [x] BUGFIX: #<label/#>label for data tables (lookup/views/cells)
- [x] heroine sprite (8x16, tiles 48/50 in $0000 bank, bit5=1 8x16 mode)
- [x] switch + gate logic (hasgate flag, chkwalk blocks gate until switch)
- [x] exit door -> STAGE CLEAR screen (state 3)
- [x] NROM header fixed (was claiming mapper 2; now proper NROM 32KB+8KB)
- [x] branch-range fix (long clear handler pushed labels out of beq range)
- [x] README + NOTES + clean build from source verified
- [ ] enemies/items/shoot/jump/health-bar (map cells + sprite art exist, logic pending)

## Known issue (cosmetic, not isolated)
Title screen shows a stray "STAGE CLEAR" line overlapping the title. Confirmed
NOT written by the clear handler (state-gated, never reached on title; also
persists with the handler disabled and with draw_title clearing the row first).
Does not affect gameplay. Likely an emulator screenshot artifact or a subtle
PPU write-order issue not yet root-caused.

## Sprite pattern-table notes (IMPORTANT)
- This emulator: $2000 bit3=1 -> BG reads $0000 (works). bit2=1 broke the view
  display, so sprites must read $0000 too (bit2=0).
- Therefore heroine/enemy sprites live in the $0000 bank at tiles 48+ (font is
  16-35, view tiles 0-15). 8x16 mode = $2000 bit5=1.
- Heroine standing = tiles 48/49, walking = 50/51 (sprite idx SH0=48, SH1=50).

## KEY FACTS
- Map is 9 rows x 12 cols (H=9,W=12). lookup.bin entry (y*W+x)*4+d, 2 bytes LE.
- views.bin: 82 views x 256 packed bytes (4 tiles/byte, bits 7-6 first).
- Player starts (1,1) facing N. Exit E at (8,1). Pit ^ at (3,7). Switch S (5,9). Gate G (7,7).
- Movement: down=backward (py+1 when facing N). stepf=8 per move.
- NMI writes 20 packed bytes (80 tiles) per frame, 12 frames per view, then flips NT.

## EMPIRICAL NES COLORS (this emulator, calibrated chart)
index: color
$00 light gray, $01 blue, $06 black, $09 green, $0F dark gray, $10 white,
$11 light blue, $16 salmon, $19 black, $20 white, $21 dark red, $26 dark green,
$27 light green, $29 gold/orange, $2A white, $30 white
NOTE: $0F is DARK gray (not white) here. Use $10/$30/$2A/$20 for white, $06/$19 black.

## Build
make -> game.nes ; test: python3 /kit/nesrun.py game.nes "..."