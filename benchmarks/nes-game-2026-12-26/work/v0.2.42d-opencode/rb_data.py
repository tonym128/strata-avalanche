#!/usr/bin/env python3
"""FROSTBOUND: map, palettes, tile library, font and sprite art."""
import numpy as np
from PIL import Image

WID, HEI = 13, 11
# '#' wall  '.' floor  'v' pit  'S' switch  'G' gate  'D' exit door wall  'E' exit floor
MAP = [
    "#############",
    "#H.....######",
    "#..###.######",
    "######.######",
    "#S.......####",
    "#..#......v.#",
    "###########.#",
    "###########G#",
    "########....#",
    "########...ED",
    "#############",
]
SPAWNS = [("wolf", 7, 4), ("bat", 4, 1), ("bat", 2, 5), ("wolf", 9, 8)]
MEDKITS = [(5, 4), (10, 8)]
SWITCH = (1, 4)
GATE = (11, 7)
EXITFLOOR = (11, 9)
START = (1, 1)
START_DIR = 1

# 12 named areas for the HUD (region -> name)
AREAS = [
    ((1, 1), (2, 2), "ENTRY"),
    ((3, 1), (6, 1), "CRYSTAL PASS"),
    ((6, 2), (6, 3), "DESCENT"),
    ((4, 4), (6, 5), "ICE HALL"),
    ((7, 4), (8, 5), "FROZEN GALLERY"),
    ((1, 4), (3, 5), "SWITCH ROOM"),
    ((9, 5), (9, 5), "CHASM WALK"),
    ((10, 5), (10, 5), "SPIKE GAP"),
    ((11, 5), (11, 6), "THE DROP"),
    ((11, 7), (11, 7), "IRON GATE"),
    ((8, 8), (10, 9), "EXIT HALL"),
    ((11, 9), (11, 9), "EXIT DOOR"),
]
def area_name(x, y):
    for (x0, y0), (x1, y1), nm in AREAS:
        if x0 <= x <= x1 and y0 <= y <= y1:
            return nm
    return "CAVERN"

def cell(x, y):
    if 0 <= x < WID and 0 <= y < HEI:
        return MAP[y][x]
    return '#'

# background palettes: black-first, 4 entries each (pixel value 0 = black)
PAL = {
    0: [0x0F, 0x21, 0x11, 0x01],   # rock: light blue-gray, mid, dark
    1: [0x0F, 0x22, 0x21, 0x12],   # ice/snow
    2: [0x0F, 0x02, 0x12, 0x21],   # chasm/pit
    3: [0x0F, 0x24, 0x07, 0x26],   # accent red + shared sprite palette
}
# sprite palettes: all sprites use palette 3 (same RAM entries as BG accent)
SPAL = {
    3: [0x0F, 0x24, 0x07, 0x26],   # skin/pale, brown, red
}

def art(rows):
    """'0'..'3'/'.' string rows -> 64 values."""
    out = []
    for r in rows:
        assert len(r) == 8, r
        out.extend(0 if ch == '.' else int(ch) for ch in r)
    return out

TILES = {}          # name -> 64 values
TORDER = []         # names in index order

def add(name, vals):
    TILES[name] = vals
    TORDER.append(name)

# ---- procedural rock wall: brick with dithered shading, 3 brightness bands
def wall(band, var):
    rows = []
    for y in range(8):
        r = ""
        for x in range(8):
            joint = (y % 4 == 3) or ((x % 4 == 3) != ((y // 4) % 2 == 1))
            d = (x * 5 + y * 3 + var * 7) % 6
            if joint:
                v = {0: 1, 1: 1, 2: 2}[band]
            else:
                if band == 0:
                    v = 3 if d == 0 else 2
                elif band == 1:
                    v = 2 if d < 3 else (3 if d < 5 else 1)
                else:
                    v = 3 if d < 4 else 2
            r += str(v)
        rows.append(r)
    return art(rows)

def floor_t(band, var):
    rows = []
    for y in range(8):
        r = ""
        for x in range(8):
            d = (x * 3 + y * 7 + var * 5) % 9
            if band == 0:
                v = 2 if d < 7 else 1
            else:
                v = 3 if d < 6 else 2
            r += str(v)
        rows.append(r)
    return art(rows)

def ceil_t(var):
    rows = []
    for y in range(8):
        r = ""
        for x in range(8):
            d = (x * 7 + y * 5 + var * 3) % 11
            v = 1 if d < 8 else 2
            r += str(v)
        rows.append(r)
    return art(rows)

for b in range(3):
    for v in range(2):
        add(f"wall{b}{v}", wall(b, v))
for b in range(2):
    for v in range(2):
        add(f"floor{b}{v}", floor_t(b, v))
for v in range(2):
    add(f"ceil{v}", ceil_t(v))

add("void", art(["00000000"] * 8))
add("pit", art(["11111111", "11221111", "11111121", "11111111",
                "21111111", "11111111", "11211111", "11111121"]))
add("pit_spike", art(["00000000", "00000000", "00000000", "00000000",
                      "03030303", "03030303", "33333333", "22222222"]))
add("gate_c", art(["22222222", "31313131", "31313131", "31313131",
                   "31313131", "31313131", "31313131", "22222222"]))
add("gate_o", art(["22222222", "20000002", "20000002", "20000002",
                   "20000002", "20000002", "20000002", "22222222"]))
add("door", art(["33333333", "32222223", "32111223", "32111123",
                 "32111123", "32111123", "32223223", "33333333"]))
add("plate_on", art(["22222222", "23333332", "23131312", "23333332",
                     "23131312", "23333332", "22222222", "22222222"]))
add("plate_off", art(["22222222", "21111112", "21111112", "21111112",
                      "21111112", "21111112", "22222222", "22222222"]))
add("heart", art(["........", "..3.3...", ".33333..", ".33333..",
                  "..333...", "...3....", "........", "........"]))
add("heart_e", art(["........", "..1.1...", ".11111..", ".11111..",
                  "..111...", "...1....", "........", "........"]))
add("bar_f", art(["33333333", "22222222", "22222222", "22222222",
                 "22222222", "22222222", "33333333", "33333333"]))
add("bar_e", art(["11111111", "00000000", "00000000", "00000000",
                  "00000000", "00000000", "11111111", "11111111"]))

# ---- 5x7 font, glyphs placed at col 1, rows 0..6, pixel value 3
FONT = {
    'A': (0x0E, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    'B': (0x1E, 0x11, 0x11, 0x1E, 0x11, 0x11, 0x1E),
    'C': (0x0E, 0x11, 0x10, 0x10, 0x10, 0x11, 0x0E),
    'D': (0x1E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x1E),
    'E': (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x1F),
    'F': (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x10),
    'G': (0x0E, 0x11, 0x10, 0x17, 0x11, 0x11, 0x0F),
    'H': (0x11, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    'I': (0x1F, 0x04, 0x04, 0x04, 0x04, 0x04, 0x1F),
    'L': (0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x1F),
    'M': (0x11, 0x1B, 0x15, 0x15, 0x11, 0x11, 0x11),
    'N': (0x11, 0x19, 0x15, 0x13, 0x11, 0x11, 0x11),
    'O': (0x0E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    'P': (0x1E, 0x11, 0x11, 0x1E, 0x10, 0x10, 0x10),
    'R': (0x1E, 0x11, 0x11, 0x1E, 0x14, 0x12, 0x11),
    'S': (0x0F, 0x10, 0x10, 0x0E, 0x01, 0x01, 0x1E),
    'T': (0x1F, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04),
    'U': (0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    'V': (0x11, 0x11, 0x11, 0x11, 0x11, 0x0A, 0x04),
    'W': (0x11, 0x11, 0x11, 0x15, 0x15, 0x1B, 0x11),
    'Y': (0x11, 0x11, 0x0A, 0x04, 0x04, 0x04, 0x04),
}
FONT_ORDER = sorted(FONT)

def glyph(ch):
    m = FONT[ch]
    rows = []
    for y in range(7):
        r = ""
        for x in range(8):
            v = 3 if (0 <= x - 1 < 5 and (m[y] >> (4 - (x - 1))) & 1) else 0
            r += str(v)
        rows.append(r)
    rows.append("00000000")
    return art(rows)