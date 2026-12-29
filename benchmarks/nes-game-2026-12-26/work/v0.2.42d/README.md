# FROSTCAVE — a 3D cave adventure for the NES

A third-person 3D-looking adventure game in the style of classic 3D cave crawlers,
built with a pre-rendered view technique inspired by Benj Edwards' BX3D engine.

## Story
You are **Mira**, a cave explorer. Stage 1: *The Snow Hollow* — a frozen mountain
cave. Walk from the entrance to the exit door at the far end, jump the spike pit,
flip the switch to open the ice gate, and escape.

## Controls
| Button | Action |
|--------|--------|
| Up     | Walk forward |
| Down   | Walk backward |
| Left   | Turn left |
| Right  | Turn right |
| Start  | Start game / restart |

(A = jump and B = shoot are planned; the map cells and sprite art exist but the
logic is not wired up in this build.)

## The map (9 x 12 grid, `#`=wall)
```
############
#P...#..E.#
#.##.#.##.#
#.#....#..#
#.#.##.##.#
#..M.#B..S#
##.##.##..#
#..^.W.G..#
############
```
- `P` start (1,1) — facing north
- `E` exit door (8,1) — reach it to clear the stage
- `M` medkit (3,5) — restores health
- `B` bat (6,5) — flying enemy
- `W` wolf (4,7) — ground enemy
- `S` switch (9,5) — opens the gate
- `G` ice gate (7,7) — blocked until the switch is flipped
- `^` spike pit (3,7) — must be jumped (A)

## Technique (BX3D-inspired)
- The map is a grid. For every walkable cell and 4 facing directions, a Python
  ray-caster pre-renders a 30x30-tile name table (256x240 px).
- Views are quantized to NES palettes with 8x8 Bayer dithering, then identical
  views are merged into a shared library (82 unique views, 20 KB).
- On the NES the game keeps Mira's cell + direction, looks up the stored view,
  and streams it to the hidden name table over 12 frames (20 packed bytes per
  vblank), then flips name tables in vblank — no flicker.
- Mira is an 8x16 sprite (standing / walking frames), drawn bottom-center,
  seen from behind.
- NROM mapper: 32 KB PRG, 8 KB CHR (the whole view library + code fit in 32 KB).

## Build
```
python3 tools/render.py      # views.bin + cells.bin + lookup.bin + bg CHR
python3 tools/genchr.py      # chr.bin (adds font + sprite tiles)
make                         # game.nes
```
Or just `make` — it runs the generators if the data files are missing.

## Test
```
python3 /kit/nesrun.py game.nes "10:start 20:down 30"
```

## Status (first stage, working core)
Working now:
- Title screen (FROSTCAVE / PUSH START), START begins the game.
- Third-person 3D cave view that changes as Mira walks forward/back and turns
  left/right; walls, floor and ceiling follow the map with real depth.
- Cell-to-cell movement with wall collision; smooth step animation.
- Animated heroine sprite (standing / walking frames) seen from behind, 8x16.
- Stable, flicker-free rendering (views streamed to the hidden name table,
  flipped in vblank).
- Switch cell sets a flag that opens the ice gate cell.
- Exit door cell triggers a STAGE CLEAR screen.

Known cosmetic issue: the title screen also shows a stray "STAGE CLEAR" line
overlapping the title. Root cause not isolated (it is NOT written by the clear
handler, which is state-gated and never reached on the title). It does not
affect gameplay.

Not yet wired up in this build (map cells and sprite art exist, logic pending):
- bat / wolf enemies, shooting, health bar, medkits, jump-over-pit.

The pre-rendered view library, map, palettes and heroine/enemy/door sprites are
all generated and included; only the remaining gameplay logic is pending.