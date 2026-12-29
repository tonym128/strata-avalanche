# FROSTFANG — a 3D cave adventure for the NES

A third-person, pre-rendered 3D adventure in the style of the first Tomb Raider,
built with a BX3D-style technique: the world is a grid, and a PC-side ray caster
(gen.py) pre-renders the view for every (cell, direction) pair. The NES just picks
the stored tile-map and draws the heroine as a sprite.

## Controls
- **D-Pad Up / Down** — walk forward / back
- **D-Pad Left / Right** — turn 90°
- **A** — jump (over the spike pit)
- **B** — shoot
- **START** — begin / restart

## Goal
You are VERA FROST. Enter the snowy mountain cave, cross the corridors and the great
hall, jump the spike pit, throw the switch to open the gate, fight the bats and wolves,
and reach the exit door at the far end to clear the stage.

## Map (grid, ~14 areas)
Corridors → larger hall → spike pit (jump) → switch wall (S) opens gate (G) →
exit door (D). Medkits restore health. Two enemy types: bats (fast, erratic) and
wolves (ground, charge).

## Build
```
make            # runs the asset generators, then ca65/ld65 -> game.nes
```
- `gen.py` — PC ray-caster: pre-renders views, writes `gamedata.bin` + `chr_bg.bin`
- `sprites.py` — packs background + sprite tiles into `chr.bin`
- `main.s` / `game.cfg` — the 6502 engine (NROM, 32 KB PRG + 8 KB CHR)

## Current status (work in progress)
The engine is written and runs: the game loop, input, the 3D view selection as the
heroine walks/turns, health, enemies, items, the switch/gate and the exit door are all
implemented in `main.s`. **However the asset pipeline is not finished**: the pre-rendered
CHR/gamedata are not yet correctly linked into the ROM, so the on-screen picture is not
yet correct. See NOTES.md for details.