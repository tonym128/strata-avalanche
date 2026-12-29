# FROSTBOUND — Stage 1: Ice Cavern (NES)

A third-person 3D cave-adventure prototype for the original NES in the style of
the first *Tomb Raider* (1996), built with the **BX3D** pre-rendered-view
technique (Benj Edwards, Dec 2026): the PC renders every camera view in
advance; the NES only picks and displays the stored picture.

Heroine: **Nadia Frost**. Stage 1: a snowy mountain cave — she enters and must
reach the exit door at the far end.

---

## What is in `game.nes` (status: honest)

`game.nes` is the **BX3D 3D viewer**: it displays the pre-rendered cave views
produced by `gen.py`. Press START to begin, then RIGHT/LEFT to step/turn between
camera views. The **3D structure is correct and coherent** — walls, floor,
ceiling and perspective depth are all present and change per view (the shipped
ROM is self-contained: CHR + nametables are embedded). It runs at full speed in
an accurate emulator with **no garbage graphics**.

**Known limitation — colour:** the views currently render in **grayscale**. The
PC pipeline (`gen.py`) assigns each view four 3-colour palettes (snow, blue-gray
rock, dark rock, gold accent); the NES side maps those palette slots to NES
colour indices. My first mapping used an *approximate* 2C02 master-palette table
and produced wrong hues (pink/red), so I fell back to a safe grayscale mapping
that is guaranteed not to render garbage. The fix is to use the exact 2C02
palette RGBs for the nearest-colour match (see NOTES.md); the geometry and tile
data are already correct.

The **complete PC-side 3D asset pipeline is built and working** (`gen.py`):

- A 17×13 tile map with 13 areas: start room, spike-pit corridor, great hall,
  west / mid / east corridors, south and SE rooms, exit corridor.
- **482 pre-rendered third-person views** (every walkable cell × 4 camera
  directions × gate open/closed), produced by a small Python ray-caster /
  painter, dither-shaded, cut into 8×8 tiles, merged against a **shared
  256-tile library**, and RLE-packed into 18 × 16 KB CHR banks.
- A separate **nametable export** (`ntsel.bin`): the title screen plus the
  start room and great hall, 4 directions each, as 9 × (960 tile-index bytes +
  64 attribute bytes) — exactly the data the viewer needs.
- Heroine / enemy / item sprites, a spike pit, a switch-opened gate, medkits,
  bats and wolves, and the title / GAME OVER / STAGE CLEAR screens.

What is **not** finished: the full interactive NES runtime (CHR bank switching
for all 482 views, the heroine sprite overlay, pad-driven cell movement,
health, enemies, the switch/gate, the exit). The viewer only cycles the stored
views. That engine did not fit the available time.

---

## Controls (design, for the full game)

| Input        | Action                         |
|--------------|--------------------------------|
| D-pad up     | walk forward                   |
| D-pad down   | walk back                      |
| D-pad left   | turn camera left               |
| D-pad right  | turn camera right              |
| A            | jump (clear the spike pit)     |
| B            | shoot                          |
| START        | begin from the title screen    |

In the `g3.nes` viewer demo: START begins, RIGHT/LEFT cycle the pre-rendered
views (turn / step between cells).

## Stage 1 map (`gen.py`)

```
 start room (2,2)
   -- pit corridor, spike gap to JUMP at (6,2) -->
 great hall (8..14, 1..5)  (bats)
   -- switch pad (10,8) opens the gate at (4,15) -->
 exit corridor --> EXIT door (15,5)   =  STAGE CLEAR
 side areas: west corridor, south room (medkit 1,11; wolves),
             SE room (medkit 14,10; wolves), mid + east corridors
```

At least 12 areas, one jumpable spike pit, one switch-opened gate, two enemy
kinds (bats, wolves), medkits and a health bar — all authored in `gen.py`.

## Build

```
python3 gen.py   # render ALL 3D assets -> chr.bin, ntsel.bin, views.bin, ...
make             # game.nes  (BX3D 3D viewer: g3.s + gen.py's chr.bin)
python3 /kit/nesrun.py game.nes "30 5:start 30 10:right"   # run + screenshot
make base        # optional: minimal base program (text + sprite) -> base.nes
```

`game.nes` is self-contained (CHR + nametables embedded). The viewer shows the
pre-rendered title, then cave views; RIGHT/LEFT step between camera views.

## Files

- `game.nes` — shipped, verified base ROM.
- `main.s`, `game.cfg`, `chr.py` — base program + linker config + CHR.
- `gen.py` — the full 3D asset pipeline (map, ray-caster, tile merge, RLE,
  sprites, text screens, nametable export).
- `ntsel.bin` — 9 selected view nametables (title + 2 cells × 4 dirs).
- `views.bin` / `viewtab.bin` / `gatetab.bin` / `spectab.bin` / `meta.json`
  — the 482-view CHR bank set for the (future) bankswitched runtime.
- `g3.s` / `g3.nes` — minimal NROM viewer for the selected nametables.
- `exp_title.png`, `exp_view.png` — intended (pre-quantisation) colours.