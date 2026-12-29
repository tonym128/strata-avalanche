# NOTES — Frost Vault (NES 3D cave adventure)

## What is built
- render.py: Python ray-caster. Renders every walkable cell x 4 dirs x gate
  open/closed (+ title/clear/over screens) into 32x30 tile pictures, 2bpp with
  dithering, merges identical tiles into one CHR library, emits:
  - chr.bin (8 KB tile library; bg tiles 0..30, sprite tiles from 32 up, all <256)
  - views.s (RODATA: viewtab, gmap, walktab, walkn, views blob table)
  - tileids.inc (sprite tile ids, `NAME = n` form)
- main.s: full game — title/play/clear/over states, player movement+turn+jump+
  shoot, 6 enemies (3 bats, 3 wolves) that approach in projected 3D and are
  shootable, bullets, medkits, health bar (hearts), switch opens gate, exit
  door = STAGE CLEAR, column-wipe view transitions, NROM 32KB PRG + 8KB CHR.

## Toolchain quirks discovered (important)
- This ca65 (V2.18 ece63f0) REJECTS named local labels `:name` and `.equ`.
  Use `NAME = n` for constants and unique global labels (fixlabels.py converts
  `:name` -> `L<n>`). Anonymous `:-`/`:+` with a following lone `:` DO work.
- 6502 has no `DEC A`, no `DEC/INC abs,Y`. Use load/sec/sbc/store.
- OAM tile index is 8-bit: sprite tiles must be < 256 (fixed by packing bg+sp
  into the first 4 KB of CHR).

## BLOCKER (unfinished)
`make` fails: many `bXX :+` branches are missing their target `:` label (the
code has `jmp Lxx` / converted labels in between), causing "Range error".
Needs a careful pass to insert lone `:` labels at each `:+` target, or rewrite
those branches as short unique-global-label branches. ~12 sites.

## game.nes currently = sandbox start kit ROM (verified working), NOT the game.

## Next steps
1. Fix all `:+` targets (add `:` labels) or convert to global labels.
2. Verify title -> play transition, view wipe, heroine sprite.
3. Tune sprite palette attribute bits (attr = palette index in bits 0-1, untested).
4. Playtest movement, enemies, switch, door.