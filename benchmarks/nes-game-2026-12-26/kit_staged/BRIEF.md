# Build brief: a 3D adventure for the NES

## The game
A game for the original NES in the style of the first Lara Croft: Tomb Raider game (1996), with a THIRD-PERSON VIEW: the camera is behind and above
the heroine, who is seen from behind, walking into a cave that has visible depth. Use your own heroine, name, graphics and level; do not copy
assets, names or logos. Build the complete FIRST STAGE: she enters a snowy mountain cave and must get to the exit door at the far end.

What the stage needs:
1. Title screen, START begins the game.
2. Third-person 3D-looking view that changes as she walks forward/back and turns left/right. Walls, floor and passages follow the map.
3. An animated heroine sprite seen from behind (standing, walking, jumping, shooting).
4. Controls: up/down walk, left/right turn, A jump, B shoot. Walls stop her.
5. A stage map with at least 12 areas: corridors, a larger hall, one gap or spike pit to jump, one switch that opens a gate.
6. At least two kinds of animal enemies (for example bats and wolves) that come closer in 3D (they grow as they approach), hurt her, and can be shot.
7. Health, medkits to pick up, a visible health bar, game over with restart.
8. The exit door ends the stage with a "STAGE CLEAR" screen.
9. It must run at a steady speed and never show garbage graphics.

## The technique: BX3D (Benj Edwards, December 2026)
BX3D is an experimental 3D engine for the NES. Its code and ROM are not public. What its author has published:
- The NES does not compute 3D. A PC renders the scene in advance for a fixed set of camera angles (32 in his demo). Each picture is cut into
  8x8 tiles. All pictures share one library of tiles; equal patterns are stored once. Shading uses dithering and gradient tiles.
- On the NES the game keeps the hero's position and the camera direction, and picks the stored picture (a tile map) that fits.
- The hero is a sprite, stored in 16 sizes, chosen by the distance to the camera. Parts behind scenery are hidden.
- It uses only the MMC5 mapper, whose extended attribute mode lets every 8x8 tile choose its own palette.
- His PC side uses Python with NumPy and Pillow; the NES side uses C/assembly tools including cc65.
A related older project, nes3d by Samuel Carlsson, plays pre-rendered animation from at most 256 tiles, merging similar tiles (about 3% wrong pixels).

How it can be applied here (you may choose another way): make the map a grid. For a view from a cell in one of 4 directions, what is visible depends
on only a few cells ahead (open or wall, left/centre/right, 3 or 4 deep). Render all needed combinations, or layers of them, on the PC with
a small Python ray caster or painter, cut into tiles, merge equal and similar tiles, and store tile maps. Extra in-between pictures make steps
and turns smooth. Keep to the budget of the mapper you choose.

## NES facts
- 6502-type CPU at 1.79 MHz, 2 KB RAM, no multiplication. Picture 256x240, 32x30 tiles. 2 bits per pixel. 4 background palettes of 3 colours + 1
  shared colour, chosen per 16x16 area (attribute table). 64 sprites of 8x8 or 8x16, at most 8 per line, 4 sprite palettes.
- A background pattern table holds 256 tiles; CHR ROM banks can be switched to show others. Without bank switching only 256 differ per screen.
- PPU memory can only be written during vblank (about 2,270 CPU cycles: roughly 100-160 tile bytes per frame besides sprite DMA) or while rendering
  is off. To change a whole picture without flicker, write it to the hidden name table over several frames, then switch with $2000 in vblank.
- Name tables at $2000/$2400, attributes at +$3C0, palettes at $3F00. After $2006 writes, set $2005 and $2000 again. Clear RAM at reset and wait two vblanks.
- Attribute table: 64 bytes at $23C0 ($27C0). Byte (row/4)*8 + (column/4) holds 4 areas of 2x2 tiles: bits 0-1 top left, 2-3 top right, 4-5 bottom left, 6-7
  bottom right.
- iNES header: "NES",$1A, PRG in 16 KB units, CHR in 8 KB units, flags 6 (low 4 bits of the mapper in bits 4-7), flags 7 (high 4 bits). Mapper 0 NROM (32 KB
  PRG, 8 KB CHR), 1 MMC1, 3 CNROM, 4 MMC3, 5 MMC5.

## Tools in the sandbox (no internet)
- cc65 2.18: `cl65`, `cc65`, `ca65`, `ld65`; linker configs, headers and libraries in /usr/share/cc65 (`-t nes` gives a 32 KB PRG + 8 KB CHR NROM program
  with its own start code, or write your own .cfg and start code).
- /kit/start: a complete, tested small program (main.s, game.cfg, chr.py, Makefile): reset code, NMI, palettes, text, pad and a moving sprite. Copy it to
  begin: `cp /kit/start/* /work/`.
- Python 3.14 with NumPy and Pillow, for rendering and tile conversion. make.
- `python3 /kit/nesrun.py game.nes "60 10:start 120 90:up 30:right"` runs the ROM in an accurate emulator with scripted buttons and saves a screenshot after
  each step. Run it without arguments for help. Use the `look` tool to see the pictures.

- Palette: $3F10, $3F14, $3F18, $3F1C are the same bytes as $3F00, $3F04, $3F08, $3F0C: the sprite palettes overwrite the background colour. Give all of them
  the same colour. $0F is black, $30 white, $00/$10/$20 greys, $01-$0C dark, $11-$1C medium, $21-$2C light colours.

## Work in stages
The game is built in six stages. You are told the present stage. Do only that stage, as small as possible. `finish` starts the check of the stage; you can run the
same check yourself at any time: `python3 /kit/check.py game.nes STAGE`. It plays the ROM and also repeats the checks of all earlier stages. When it passes, the
ROM is saved and you get the next stage.

The checks read these fixed zero page addresses, so the game must keep them up to date (the linker config leaves $F0-$FF free):
- $F0 frame counter, +1 in every NMI, always, in every state   - $F1 state: 0 title, 1 play, 2 game over, 3 stage clear
- $F2, $F3 the heroine's map cell x, y      - $F4 direction 0-3     - $F5 health     - $F6 enemies alive    - $F7 1 when the gate is open
Sprites are copied from $0200-$02FF.

## Deliver in /work
`game.nes`, all sources, a `Makefile` that builds everything, a short `README.md`, and NOTES.md (design, memory map, what is done).
