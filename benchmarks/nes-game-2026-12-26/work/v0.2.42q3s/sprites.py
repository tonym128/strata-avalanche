#!/usr/bin/env python3
"""Generates chr.bin: bg tiles 0-71 from chr_bg.bin + sprite tiles 72-255.

Sprite tile layout (8x8 tiles):
  72-73  heroine stand   (8x16, top/bottom)
  74-75  heroine walk1
  76-77  heroine walk2
  78-79  heroine jump
  80-81  heroine shoot
  82-85  bat frame0 (TL,TR,BL,BR)
  86-89  bat frame1
  90-93  wolf  (TL,TR,BL,BR)
  94     medkit
  95     bullet
  96-98  fx (flash, spark, puff)
"""
import numpy as np

# palette values: 0=transparent/bg, 1=dark, 2=mid, 3=light
def split16(buf):
    """16x16 buffer -> 4 tiles (TL,TR,BL,BR)."""
    return [buf[0:8, 0:8], buf[0:8, 8:16], buf[8:16, 0:8], buf[8:16, 8:16]]

def split16v(buf):
    """16x8 buffer (16 rows) -> 2 tiles (top,bottom)."""
    return [buf[0:8, :], buf[8:16, :]]

def px16():
    return np.zeros((16, 16), np.uint8)

# ---------------- heroine (back view, 8 wide x 16 tall) ----------------
def hero_buf():
    b = np.zeros((16, 8), np.uint8)
    return b

def h_stand():
    b = hero_buf()
    # hair/head rows 0-4
    b[0, 2:6] = 1; b[1, 2:6] = 1; b[2, 2:6] = 1; b[3, 2:6] = 1
    b[4, 3:5] = 3                      # neck
    # jacket rows 5-9
    b[5, 1:7] = 2; b[6, 1:7] = 2; b[7, 1:7] = 2; b[8, 1:7] = 2
    b[5, 0] = 2; b[6, 0] = 2; b[5, 7] = 2; b[6, 7] = 2   # arms
    # belt
    b[9, 2:6] = 1
    # pants rows 10-13
    b[10, 2:4] = 1; b[10, 4:6] = 1
    b[11, 2:4] = 1; b[11, 4:6] = 1
    b[12, 2:4] = 1; b[12, 4:6] = 1
    # boots rows 13-15
    b[13, 2:4] = 1; b[13, 4:6] = 1
    b[14, 1:4] = 1; b[14, 4:7] = 1
    b[15, 1:4] = 1; b[15, 4:7] = 1
    return b

def h_walk1():
    b = h_stand()
    # legs apart
    b[10, 1:3] = 1; b[10, 5:7] = 1
    b[11, 1:3] = 1; b[11, 5:7] = 1
    b[12, 0:2] = 1; b[12, 6:8] = 1
    b[13, 0:2] = 1; b[13, 6:8] = 1
    b[14, 0:3] = 1; b[14, 5:8] = 1
    b[15, 0:3] = 1; b[15, 5:8] = 1
    return b

def h_walk2():
    b = h_stand()
    # legs together (narrower)
    for y in range(10, 16):
        b[y, 3:5] = 1
    b[15, 2:6] = 1
    return b

def h_jump():
    b = hero_buf()
    b[0, 2:6] = 1; b[1, 2:6] = 1; b[2, 2:6] = 1; b[3, 2:6] = 1
    b[4, 3:5] = 3
    b[5, 1:7] = 2; b[6, 1:7] = 2; b[7, 1:7] = 2; b[8, 1:7] = 2
    b[4, 0] = 3; b[5, 0] = 3; b[4, 7] = 3; b[5, 7] = 3   # arms up
    b[9, 2:6] = 1
    b[10, 2:4] = 1; b[10, 4:6] = 1
    b[11, 1:3] = 1; b[11, 5:7] = 1     # legs tucked
    b[12, 1:3] = 1; b[12, 5:7] = 1
    b[13, 2:4] = 1; b[13, 4:6] = 1
    return b

def h_shoot():
    b = h_stand()
    # right arm extended with gun
    b[6, 7] = 3; b[6, 6] = 2
    b[7, 7] = 3
    return b

# ---------------- bat 16x16 ----------------
def bat_buf(wings):
    b = px16()
    # body: center columns 6-9, rows 5-11
    b[5:11, 6:10] = 1
    b[4, 7:9] = 1                      # head
    b[5, 7] = 3; b[5, 8] = 3           # eyes
    b[11, 7:9] = 1                     # tail
    if wings == 'up':
        for x in range(0, 6):
            b[5 - x // 2, x] = 2
            b[6 - x // 2, x] = 1
        for x in range(10, 16):
            b[5 - (15 - x) // 2, x] = 2
            b[6 - (15 - x) // 2, x] = 1
    else:
        for x in range(0, 6):
            b[8 + x // 2, x] = 2
            b[9 + x // 2, x] = 1
        for x in range(10, 16):
            b[8 + (15 - x) // 2, x] = 2
            b[9 + (15 - x) // 2, x] = 1
    return b

# ---------------- wolf 16x16 (facing camera) ----------------
def wolf_buf():
    b = px16()
    # head rows 0-6, cols 4-11
    b[0, 4:6] = 1; b[0, 9:11] = 1      # ears
    b[1, 4:11] = 1
    b[2, 4:11] = 2
    b[3, 5] = 3; b[3, 9] = 3           # eyes
    b[4, 4:11] = 1
    b[5, 6:9] = 2                      # snout
    # body rows 6-12
    b[6:12, 3:12] = 1
    b[6, 3:12] = 2
    # legs rows 12-15
    b[12:15, 3:5] = 1; b[12:15, 10:12] = 1
    b[15, 2:5] = 1; b[15, 10:13] = 1
    return b

def tile_bytes(px):
    px = np.asarray(px, np.uint8)
    return np.packbits(px & 1, axis=1).tobytes() + np.packbits(px >> 1, axis=1).tobytes()

def main():
    bg = open("chr_bg.bin", "rb").read()
    assert len(bg) == 72 * 16
    out = bytearray(bg)
    spr = []
    for f in (h_stand, h_walk1, h_walk2, h_jump, h_shoot):
        spr += split16v(f())
    assert len(spr) == 10
    for w in ('up', 'down'):
        spr += split16(bat_buf(w))
    assert len(spr) == 18
    spr += split16(wolf_buf())
    assert len(spr) == 22
    # medkit
    m = np.zeros((8, 8), np.uint8)
    m[1:7, 1:7] = 3
    m[3, 2:6] = 1; m[2:6, 3] = 1
    spr.append(m)
    # bullet
    b = np.zeros((8, 8), np.uint8)
    b[3:5, 2:6] = 3; b[3, 1] = 2; b[4, 1] = 2
    spr.append(b)
    # fx
    f = np.zeros((8, 8), np.uint8)
    f[3, 2:6] = 3; f[4, 2:6] = 3; f[2:6, 3] = 3; f[2:6, 4] = 3
    spr.append(f)
    f = np.zeros((8, 8), np.uint8)
    f[1, 1] = 3; f[1, 6] = 3; f[6, 1] = 3; f[6, 6] = 3
    f[3, 3] = 3; f[3, 4] = 3; f[4, 3] = 3; f[4, 4] = 3
    spr.append(f)
    f = np.zeros((8, 8), np.uint8)
    f[2, 2] = 2; f[2, 5] = 2; f[5, 2] = 2; f[5, 5] = 2
    spr.append(f)
    assert len(spr) == 27
    while len(spr) < 184:
        spr.append(np.zeros((8, 8), np.uint8))
    for t in spr:
        out += tile_bytes(t)
    assert len(out) == 8192
    open("chr.bin", "wb").write(bytes(out))
    print("chr.bin:", len(out), "bytes")

if __name__ == '__main__':
    main()