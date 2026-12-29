# Frost Vault — a 3D cave adventure for the NES (first stage)

A third-person "3D" adventure in the style of early Tomb Raider: the camera sits
behind and above the heroine as she walks a snowy mountain cave toward the exit.

## Status (build in progress)

The game source is complete in intent but the final assembly has an unresolved
issue: this sandbox's ca65 build rejects *named* local labels (`:name`) and the
code uses many anonymous `:+` branch targets that are missing their `:` labels,
so `make` currently fails with branch range errors. The tile/view pipeline,
map, sprites, enemies, projection and game logic are all written; the remaining
work is mechanical label cleanup.

A known-good reference ROM (the sandbox start kit) is left at `game.nes` so the
toolchain and emulator are verified working.

## Controls
- D-pad Up / Down — walk forward / back
- D-pad Left / Right — turn
- A — jump (clears the spike pit)
- B — shoot
- START — start / restart

## Map (8x8 grid, # wall, . floor, G gate, D door, W switch, P pit)
```
########
#.#....#
#...#..#
#.#....#
...G....
...W...P
#......#
########
```
Start at (1,6) facing north. Walk north through the gate corridor, across the
hall, jump the pit (P) to reach the switch (W) side, shoot the switch to open
the gate (G), then reach the exit door (D) at the far end for STAGE CLEAR.

## Technique
- Pre-rendered 3D: a Python ray-caster (render.py) renders every walkable cell
  x 4 directions x gate-open/closed into 32x30 tile pictures, dithers them to
  2bpp, merges identical tiles, and emits a tile library (chr.bin) plus per-view
  name/attr tables (views.s). The NES picks the stored picture for the current
  cell+direction and does a column wipe when the view changes.
- Heroine, bats and wolves are sprites projected from world space (8.8 fixed
  point) with 3 depth tiers; they grow as they approach.
- MMC5-free: NROM, 32 KB PRG + 8 KB CHR.

## Build
    make        # renders chr.bin/views.s, assembles main.s + views.s, links game.nes