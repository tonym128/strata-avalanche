#!/usr/bin/env python3
"""Sprite art for FROSTBOUND. All sprites are 8x16 slots (32 bytes each = 2 CHR tiles).
Art chars: '.' transparent, '1','2','3' palette colours.
Slot map: 0-3 heroine stand, 4-7 walk1, 8-11 walk2, 12-15 jump, 16-19 shoot,
20-27 bats (size*2+frame), 28-35 wolves, 36 medkit S, 37 medkit L, 38 heart full,
39 heart empty, 40 flash, 41 flash2. (8x8 sprites use tile slot*2, rows 0-7.)"""
import numpy as np
from PIL import Image

NSLOT = 57
out = bytearray()

def emit16(a):
    """a: 16 rows x 8 cols -> 32 bytes (two 8x8 tiles)"""
    a = np.clip(np.asarray(a, np.uint8), 0, 3)
    out.extend(np.packbits(a[:8] & 1, axis=1).tobytes())
    out.extend(np.packbits(a[:8] >> 1, axis=1).tobytes())
    out.extend(np.packbits(a[8:] & 1, axis=1).tobytes())
    out.extend(np.packbits(a[8:] >> 1, axis=1).tobytes())

def art2arr(art):
    H = len(art); W = max(len(r) for r in art)
    a = np.zeros((H, W), np.uint8)
    for y, row in enumerate(art):
        for x, c in enumerate(row):
            a[y, x] = "123".index(c) + 1 if c in "123" else 0
    return a

def heroine(legs, arm=None):
    base = [
        "......3333......",
        ".....333333.....",
        "....33333333....",
        "....33333333....",
        "....33333333....",
        "....33333333....",
        ".....333333.....",
        "......3333......",
        ".....111111.....",
        "....11111111....",
        "...1111111111...",
        "..111111111111..",
        "..111333333111..",
        "..111333333111..",
        "..111333333111..",
        "..111333333111..",
        "..111333333111..",
        "..111333333111..",
        "...1133333311...",
        "....11222211....",
        ".....111111.....",
        ".....222222.....",
        ".....222222.....",
    ]
    if arm == "shoot":
        base[4] = "....33333333..1."
        base[5] = "....33333333..1."
        base[6] = ".....333333..11."
        base[7] = "......3333.1111."
        base[8] = ".....1111111.1.."
    rows = base + legs
    assert len(rows) == 32, len(rows)
    a = art2arr(rows)
    # split into 4 8x16 blocks: TL,TR,BL,BR
    emit16(a[:16, :8]); emit16(a[:16, 8:]); emit16(a[16:, :8]); emit16(a[16:, 8:])

LEGS_STAND = [
    ".....22..22.....",
    ".....22..22.....",
    ".....22..22.....",
    ".....22..22.....",
    ".....22..22.....",
    ".....22..22.....",
    ".....33..33.....",
    ".....33..33.....",
    "....333..333....",
]
LEGS_W1 = [
    "....22....22....",
    "....22....22....",
    "....22....22....",
    "...22......22...",
    "...22......22...",
    "...33......22...",
    "..333......33...",
    "..333......3....",
    "...3............",
]
LEGS_W2 = [
    ".....22..22.....",
    ".....22..22.....",
    "....22....22....",
    "....22.....22...",
    "...22......22...",
    "...33......22...",
    "...33.......33..",
    "...3............",
    "................",
]
LEGS_JUMP = [
    "....222..222....",
    "....22....22....",
    "...333....333...",
    "...33......33...",
    "................",
    "................",
    "................",
    "................",
    "................",
]

BAT0 = [
    "................",
    ".2............2.",
    ".22..........22.",
    ".222........222.",
    ".2223......3222.",
    ".22233....33222.",
    "..2223333333222.",
    "..2222333332222.",
    "...2222333222...",
    "....22233322....",
    ".....223332.....",
    "......23332.....",
    ".......333......",
    ".......3.3......",
    "................",
    "................",
]
BAT1 = [r for r in reversed(BAT0)]

WOLF0 = [
    "................",
    "................",
    "................",
    "................",
    ".33.............",
    ".3233...........",
    ".32233..........",
    "..3223333333....",
    "..32222222233...",
    "..322222222233..",
    "...3333333333...",
    "...3.3...3.3....",
    "...3.3...3.3....",
    "..33.33..33.33..",
    "................",
    "................",
]
WOLF1 = [
    "................",
    "................",
    "................",
    "................",
    ".33.............",
    ".3233...........",
    ".32233..........",
    "..3223333333....",
    "..32222222233...",
    "..322222222233..",
    "...3333333333...",
    "..3...3...3.3...",
    ".3...3...3..3...",
    "33..33..33..33..",
    "................",
    "................",
]

MED = [
    "33333333",
    "31111113",
    "31122113",
    "31222213",
    "31122113",
    "31111113",
    "33333333",
    "........",
]
HEART_F = [
    ".22.22..",
    "2122222.",
    "2222222.",
    "2222222.",
    ".22222..",
    "..222...",
    "...2....",
    "........",
]
HEART_E = [r.replace("2", "3").replace("1", "3") for r in HEART_F]
FLASH = [
    "...11...",
    "...11...",
    ".1.11.1.",
    "..1111..",
    ".111111.",
    "11.11.11",
    "...11...",
    "...11...",
]
FLASH2 = [
    "........",
    "...11...",
    "...11...",
    "..1111..",
    "...11...",
    "...11...",
    "........",
    "........",
]

def scale_art(art, w, h):
    a0 = art2arr(art)
    im = Image.fromarray(a0 * 85).resize((w, h), Image.NEAREST)
    a = (np.asarray(im) > 40).astype(np.uint8)
    c = np.zeros((16, 16), np.uint8)
    c[16 - h:16, :w] = a[:, :w]
    return c

def build():
    heroine(LEGS_STAND)
    heroine(LEGS_W1)
    heroine(LEGS_W2)
    heroine(LEGS_JUMP)
    heroine(LEGS_STAND, arm="shoot")
    for size, (w, h) in enumerate([(8, 8), (12, 10), (16, 13), (16, 16)]):
        for fr, art in enumerate([BAT0, BAT1]):
            c = scale_art(art, w, h)
            emit16(c[:, :8]); emit16(c[:, 8:])
    for size, (w, h) in enumerate([(8, 8), (12, 10), (16, 13), (16, 16)]):
        for fr, art in enumerate([WOLF0, WOLF1]):
            c = scale_art(art, w, h)
            emit16(c[:, :8]); emit16(c[:, 8:])
    # 8x8 items: art in rows 0-7 of slot
    for art in [MED, HEART_F, HEART_E, FLASH, FLASH2]:
        a = art2arr(art)
        c = np.zeros((16, 8), np.uint8)
        c[:8] = a
        emit16(c)
    assert len(out) == NSLOT * 32, len(out)
    data = bytes(out).ljust(4096, b"\0")
    # preview sheet
    sheet = np.zeros(((NSLOT + 6) // 7 * 17, 7 * 17, 3), np.uint8)
    cols = [(0, 0, 0), (228, 72, 56), (140, 36, 32), (96, 56, 28)]
    pal1 = [(0, 0, 0), (168, 176, 196), (104, 110, 136), (48, 50, 70)]
    pal2 = [(0, 0, 0), (252, 252, 252), (228, 64, 48), (140, 24, 24)]
    arr = np.frombuffer(data[:NSLOT*32], np.uint8).reshape(NSLOT, 2, 16)
    for s in range(NSLOT):
        px = np.zeros((16, 16), np.uint8)
        for t in range(2):
            lo = np.unpackbits(arr[s, t, :8]).reshape(8, 8)
            hi = np.unpackbits(arr[s, t, 8:]).reshape(8, 8)
            px[t * 8:(t + 1) * 8, :8] = (lo | hi << 1)
        sy, sx = (s // 7) * 17, (s % 7) * 17
        pal = cols if s < 20 else (pal1 if s < 52 else pal2)
        rgb = np.zeros((16, 16, 3), np.uint8)
        for ci in range(4):
            rgb[px == ci] = pal[ci]
        sheet[sy:sy + 16, sx:sx + 16] = rgb[..., :3]
    Image.fromarray(sheet).resize((sheet.shape[1] * 4, sheet.shape[0] * 4), Image.NEAREST).save("prev_sprites.png")
    return data

if __name__ == "__main__":
    build()
    print("sprites ok")