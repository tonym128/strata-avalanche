#!/usr/bin/env python3
"""Generate chr.bin: tiles 0-3 = solid bg colors, tiles 256+ = sprites."""
import numpy as np

def solid(ci):
    lo = 0xFF if ci & 1 else 0x00
    hi = 0xFF if ci & 2 else 0x00
    return bytes([lo]*8 + [hi]*8)

# sprite pixels: 0=transparent, 1,2,3 = sprite palette colors
# Heroine seen from behind (8 wide x 16 tall), 2 frames
HER0 = [
"  1111  ",
" 111111 ",
" 111111 ",
"  1221  ",
"  1221  ",
" 112211 ",
" 112211 ",
" 112211 ",
"  1221  ",
"  1221  ",
" 112211 ",
" 1  2  1",
" 1  2  1",
"   11   ",
"  1  1  ",
"  11 11 ",
]
HER1 = [
"  1111  ",
" 111111 ",
" 111111 ",
"  1221  ",
"  1221  ",
" 112211 ",
" 112211 ",
" 112211 ",
"  1221  ",
"  1221  ",
" 112211 ",
"  1 2 1 ",
" 1 2  1 ",
"  11 1  ",
"  1  11 ",
" 11  1  ",
]
BAT = [
"1      1",
"11    11",
"111  111",
"11111111",
" 112211 ",
"  1221  ",
"   11   ",
"        ",
]
WOLF = [
"        ",
" 11  11 ",
" 111111 ",
" 112211 ",
" 111111 ",
" 111111 ",
" 1 11 1 ",
" 11  11 ",
]
MED = [
"        ",
" 333333 ",
" 333333 ",
" 332233 ",
" 332233 ",
" 333333 ",
" 333333 ",
"        ",
]
DOOR_T = [
"22222222",
"22222222",
"22111122",
"22111122",
"22111122",
"22111122",
"22111122",
"22111122",
]
DOOR_B = [
"22111122",
"22111122",
"22111122",
"22111122",
"22111122",
"22111122",
"22111122",
"22222222",
]

def to_tile(rows):
    """rows: list of 8 strings of 8 chars (space=0, '1'-'3'). Return 16 bytes.
    PPU format: byte y = scanline y, bit 7 = leftmost pixel."""
    lo = bytearray(8); hi = bytearray(8)
    for y in range(8):
        r = rows[y].ljust(8)
        for x in range(8):
            ch = r[x]
            c = 0 if ch==' ' else int(ch)
            if c & 1: lo[y] |= 1<<(7-x)
            if c & 2: hi[y] |= 1<<(7-x)
    return bytes(lo)+bytes(hi)

def to_tile16(rows):
    """rows: 16 strings of 8 chars. Return 32 bytes (two 8x8 tiles)."""
    return to_tile(rows[:8]) + to_tile(rows[8:])

# ---- simple 8x8 font (space=0, '1'=fg). tiles 16..16+n ----
FONT = {
' ':["        ","        ","        ","        ","        ","        ","        ","        "],
'A':["  1111  "," 1    1 "," 1    1 "," 111111 "," 1    1 "," 1    1 "," 1    1 ","        "],
'C':["  1111  "," 1    1 "," 1      "," 1      "," 1      "," 1    1 ","  1111  ","        "],
'E':[" 111111 "," 1      "," 1      "," 1111   "," 1      "," 1      "," 111111 ","        "],
'F':[" 111111 "," 1      "," 1      "," 1111   "," 1      "," 1      "," 1      ","        "],
'G':["  1111  "," 1    1 "," 1      "," 1  111 "," 1    1 "," 1    1 ","  1111  ","        "],
'H':[" 1    1 "," 1    1 "," 1    1 "," 111111 "," 1    1 "," 1    1 "," 1    1 ","        "],
'K':[" 1   1 "," 1  1  "," 1 1   "," 11    "," 1 1   "," 1  1  "," 1   1 ","        "],
'L':[" 1      "," 1      "," 1      "," 1      "," 1      "," 1      "," 111111 ","        "],
'M':[" 1    1 "," 11  11 "," 1 11 1 "," 1    1 "," 1    1 "," 1    1 "," 1    1 ","        "],
'O':["  1111  "," 1    1 "," 1    1 "," 1    1 "," 1    1 "," 1    1 ","  1111  ","        "],
'P':[" 11111  "," 1    1 "," 1    1 "," 11111  "," 1      "," 1      "," 1      ","        "],
'R':[" 11111  "," 1    1 "," 1    1 "," 11111  "," 1  1   "," 1   1  "," 1    1 ","        "],
'S':["  11111 "," 1      "," 1      ","  1111  ","      1 ","      1 "," 11111  ","        "],
'T':[" 111111 ","   11   ","   11   ","   11   ","   11   ","   11   ","   11   ","        "],
'U':[" 1    1 "," 1    1 "," 1    1 "," 1    1 "," 1    1 "," 1    1 ","  1111  ","        "],
'V':[" 1    1 "," 1    1 "," 1    1 "," 1    1 "," 1    1 ","  1  1  ","   11   ","        "],
'0':["  1111  "," 1    1 "," 1   11 "," 1  1 1 "," 11   1 "," 1    1 ","  1111  ","        "],
'1':["   11   ","  111   ","   11   ","   11   ","   11   ","   11   ","  1111  ","        "],
'2':["  1111  "," 1    1 ","      1 ","  1111  "," 1      "," 1      "," 111111 ","        "],
}
def font_tile(ch):
    return to_tile(FONT.get(ch, FONT[' ']))

chr_data = bytearray(8192)
# bg tiles 0-3 = solid colors, 4-9 = dither pairs (0,1),(1,2),(2,3) x2 phases
for ci in range(4):
    chr_data[ci*16:(ci+1)*16] = solid(ci)
def dither(a, b, phase):
    lo = bytearray(8); hi = bytearray(8)
    for y in range(8):
        for x in range(8):
            c = a if (x+y+phase)%2==0 else b
            if c & 1: lo[y] |= 1<<(7-x)
            if c & 2: hi[y] |= 1<<(7-x)
    return bytes(lo)+bytes(hi)
for a in range(3):
    chr_data[(4+a*2)*16:(4+a*2)*16+16] = dither(a, a+1, 0)
    chr_data[(4+a*2+1)*16:(4+a*2+1)*16+16] = dither(a, a+1, 1)
# sprite tiles in $0000 bank (sprites read from $0000 with bit2=0)
# font uses tiles 16-35; sprites start at 48
def put(tileidx, data):
    off = tileidx*16
    chr_data[off:off+len(data)] = data

put(48, to_tile16(HER0))   # heroine frame0 standing (tiles 48,49) 8x16
put(50, to_tile16(HER1))   # heroine frame1 walking (tiles 50,51)
put(52, to_tile(BAT))      # bat (tile 52, used as 8x16 pair 52,53)
put(54, to_tile(WOLF))     # wolf
put(56, to_tile(MED))      # medkit
put(58, to_tile(DOOR_T))   # door top
put(59, to_tile(DOOR_B))   # door bottom
# font tiles at 16.. (48 slots)
FONT_CHARS = "ACEFGHKLMOPRSTUV012 "
font_map = {}
for i,ch in enumerate(FONT_CHARS):
    ti = 16 + i
    put(ti, font_tile(ch))
    font_map[ch] = ti
import json
json.dump(font_map, open("fontmap.json","w"))
open("chr.bin","wb").write(bytes(chr_data))
print("chr.bin written, font tiles:", font_map)