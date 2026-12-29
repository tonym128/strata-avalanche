#!/usr/bin/env python3
"""Renders CHR + pre-rendered 3D views for the NES game.
Outputs: chr.bin, views.bin, views.s (asm: view table + incbin), tileids.inc
"""
import numpy as np

W, H = 256, 240
K = 128.0          # focal length in pixels
HORIZON = 120.0
EYE = 0.5          # camera height in cell units

# ---------------------------------------------------------------- map
MAP = [
    "########",
    "#..W.GD#",
    "#.######",
    "#.#....#",
    "#P#....#",
    "#.#S.#.#",
    "#......#",
    "########",
]
MAPW, MAPH = 8, 8

def celltype(x, y):
    if x < 0 or y < 0 or x >= MAPW or y >= MAPH:
        return 2
    c = MAP[y][x]
    if c == '#':
        return 1 if y in (1, 2, 5, 6) else 2
    if c == 'G':
        return 3
    if c == 'D':
        return 4
    if c == 'S':
        return 5
    return 0

def is_wall(x, y, gate_open):
    t = celltype(x, y)
    if t == 3:
        return not gate_open
    return t != 0

# ---------------------------------------------------------------- palettes
PAL = {
    0: [0x0F, 0x11, 0x21, 0x30],   # ice wall: black, blue, lightblue, white
    1: [0x0F, 0x00, 0x10, 0x30],   # floor snow: black, gray, lgray, white
    2: [0x0F, 0x06, 0x16, 0x26],   # rock: black, brown, mid, light
    3: [0x0F, 0x09, 0x19, 0x29],   # gold: door/switch/glow
}
SPAL = [
    [0x0F, 0x0F, 0x21, 0x30],   # heroine
    [0x0F, 0x03, 0x13, 0x23],   # bat
    [0x0F, 0x06, 0x16, 0x26],   # wolf
    [0x0F, 0x16, 0x30, 0x26],   # misc
]

# ---------------------------------------------------------------- tiles
tiles = []
tile_index = {}

def add_tile(name, fn, pal):
    a = np.zeros((8, 8), np.uint8)
    for y in range(8):
        for x in range(8):
            a[y, x] = fn(x, y)
    tile_index[name] = len(tiles)
    tiles.append((a, pal))
    return len(tiles) - 1

def solid(c):
    return lambda x, y: c

def brick(base, dark):
    def f(x, y):
        if y == 0 or y == 4:
            return dark
        seam = (x + (4 if y >= 4 else 0)) % 8 == 0
        return dark if seam else base
    return f

def dither(a, b):
    return lambda x, y: a if (x + y) % 2 == 0 else b

def snow(base, spark):
    def f(x, y):
        if (x * 3 + y * 5) % 11 == 0:
            return spark
        return base
    return f

T = {}
T['ice_hi'] = add_tile('ice_hi', brick(2, 1), 0)
T['ice_hi2'] = add_tile('ice_hi2', brick(3, 2), 0)
T['ice_md'] = add_tile('ice_md', brick(1, 0), 0)
T['ice_md2'] = add_tile('ice_md2', brick(2, 1), 0)
T['ice_lo'] = add_tile('ice_lo', solid(0), 0)
T['ice_d1'] = add_tile('ice_d1', dither(1, 0), 0)
T['ice_d2'] = add_tile('ice_d2', dither(2, 1), 0)
T['rock_hi'] = add_tile('rock_hi', brick(3, 2), 2)
T['rock_md'] = add_tile('rock_md', brick(2, 1), 2)
T['rock_lo'] = add_tile('rock_lo', brick(1, 0), 2)
T['rock_d1'] = add_tile('rock_d1', dither(2, 1), 2)
T['rock_d2'] = add_tile('rock_d2', dither(3, 2), 2)
T['flo_hi'] = add_tile('flo_hi', snow(3, 3), 1)
T['flo_md'] = add_tile('flo_md', snow(2, 3), 1)
T['flo_lo'] = add_tile('flo_lo', snow(1, 2), 1)
T['flo_d1'] = add_tile('flo_d1', dither(2, 1), 1)
T['flo_d2'] = add_tile('flo_d2', dither(3, 2), 1)
T['cei_hi'] = add_tile('cei_hi', solid(2), 2)
T['cei_md'] = add_tile('cei_md', solid(1), 2)
T['cei_lo'] = add_tile('cei_lo', solid(0), 2)
T['pit'] = add_tile('pit', dither(1, 0), 1)
T['spike'] = add_tile('spike', lambda x, y: 2 if (x % 2 == 0 and y >= 2) else 0, 1)
T['gate'] = add_tile('gate', lambda x, y: 2 if (x % 2 == 0 or y == 3) else 1, 1)
T['gate_lo'] = add_tile('gate_lo', lambda x, y: 1 if (x % 2 == 0 or y == 3) else 0, 1)
T['door'] = add_tile('door', lambda x, y: 3 if (x in (0, 7) or y in (0, 7) or (x + y) % 7 == 0) else 2, 3)
T['door_lo'] = add_tile('door_lo', lambda x, y: 2 if (x in (0, 7) or y in (0, 7)) else 1, 3)
T['glow'] = add_tile('glow', lambda x, y: 3 if (x + y) % 2 == 0 else 2, 3)
T['sw_off'] = add_tile('sw_off', lambda x, y: 1 if 2 <= x <= 5 and 2 <= y <= 5 else 2, 3)
T['sw_on'] = add_tile('sw_on', lambda x, y: 3 if 2 <= x <= 5 and 2 <= y <= 5 else 2, 3)
T['black'] = add_tile('black', solid(0), 1)
T['white'] = add_tile('white', solid(3), 1)

# ---------------------------------------------------------------- sprites
SP_BASE = len(tiles)
if SP_BASE & 1:
    SP_BASE += 1
sp_tiles = []
sp_index = {}
sp_bytes = 0

def add_sp_tile(name, arr, pal):
    global sp_bytes
    sp_index[name] = SP_BASE + sp_bytes // 16
    sp_tiles.append((arr, pal))
    sp_bytes += arr.shape[0] * 2

def sprite_from_16x16(name, px, pal):
    a = np.zeros((16, 16), np.uint8)
    for y in range(16):
        for x in range(16):
            c = px[y][x]
            a[y, x] = 0 if c == '.' else int(c)
    for col in range(2):
        add_sp_tile(f"{name}_{col}", a[:, col * 8:(col + 1) * 8], pal)
    return [sp_index[f"{name}_{c}"] for c in range(2)]

def sprite_from_8x8(name, px, pal):
    a = np.zeros((16, 8), np.uint8)
    for y in range(8):
        for x in range(8):
            c = px[y][x]
            a[y, x] = 0 if c == '.' else int(c)
    add_sp_tile(name, a, pal)
    return sp_index[name]

def sprite_small(name, px16, pal):
    # 8x8 downsample of 16x16 art, placed in top 8 rows of a 16-row tile
    a = np.zeros((16, 8), np.uint8)
    for y in range(8):
        for x in range(8):
            c = px16[y * 2][x * 2]
            a[y, x] = 0 if c == '.' else int(c)
    add_sp_tile(name, a, pal)
    return sp_index[name]

HERO = {}
HERO['idle'] = sprite_from_16x16('hero_idle', [
    "................",
    ".....111111.....",
    "....11111111....",
    "....11111111....",
    "....11222211....",
    "....11222211....",
    "...1122222211...",
    "...1122332211...",
    "...1122332211...",
    "...1122222211...",
    "....11222211....",
    "....11222211....",
    ".....111111.....",
    ".....22..22.....",
    ".....22..22.....",
    ".....33..33.....",
], 0)
HERO['walk1'] = sprite_from_16x16('hero_walk1', [
    "................",
    ".....111111.....",
    "....11111111....",
    "....11111111....",
    "....11222211....",
    "....11222211....",
    "...1122222211...",
    "...1122332211...",
    "...1122332211...",
    "...1122222211...",
    "....11222211....",
    "....11222211....",
    ".....111111.....",
    "....22....22....",
    "...22......22...",
    "...33......33...",
], 0)
HERO['walk2'] = sprite_from_16x16('hero_walk2', [
    "................",
    ".....111111.....",
    "....11111111....",
    "....11111111....",
    "....11222211....",
    "....11222211....",
    "...1122222211...",
    "...1122332211...",
    "...1122332211...",
    "...1122222211...",
    "....11222211....",
    "....11222211....",
    ".....111111.....",
    "......2222......",
    "......2222......",
    "......3333......",
], 0)
HERO['jump'] = sprite_from_16x16('hero_jump', [
    "................",
    ".....111111.....",
    "....11111111....",
    "....11111111....",
    "....11222211....",
    "....11222211....",
    "..111222222111..",
    "..111223322111..",
    "...1122332211...",
    "...1122222211...",
    "....11222211....",
    "....11222211....",
    ".....111111.....",
    "....22....22....",
    "....22....22....",
    "....33....33....",
], 0)
HERO['shoot'] = sprite_from_16x16('hero_shoot', [
    "................",
    ".....111111.....",
    "....11111111....",
    "....11111111....",
    "....11222211....",
    "....11222211....",
    "...1122222211...",
    "...112233221133.",
    "...1122332211...",
    "...1122222211...",
    "....11222211....",
    "....11222211....",
    ".....111111.....",
    ".....22..22.....",
    ".....22..22.....",
    ".....33..33.....",
], 0)

BAT_ART = {
'f1': [
    "................",
    "................",
    "................",
    "1..............1",
    "11............11",
    "111..2222..111..",
    "1111.2222.1111..",
    "111112222211111.",
    ".11112222221111.",
    "..111122221111..",
    "....111222111...",
    "......111111....",
    ".......222......",
    "................",
    "................",
    "................",
],
'f2': [
    "................",
    "................",
    "................",
    "................",
    "................",
    "111..2222..111..",
    "1111.2222.1111..",
    "111112222211111.",
    ".11112222221111.",
    "..111122221111..",
    "....111222111...",
    "......111111....",
    ".......222......",
    "........1.......",
    ".......111......",
    "................",
],
}
BAT = {}
for k, art in BAT_ART.items():
    BAT[k] = sprite_from_16x16('bat_' + k, art, 1)
    BAT[k + 's'] = sprite_small('bat_' + k + 's', art, 1)

WOLF_ART = {
'f1': [
    "................",
    "................",
    "................",
    "................",
    "......2....2....",
    "......22..22....",
    ".....22222222...",
    ".....21222212...",
    ".....22222222...",
    "......222222....",
    "......222222....",
    ".....22....22...",
    ".....22....22...",
    ".....33....33...",
    "................",
    "................",
],
'f2': [
    "................",
    "................",
    "................",
    "................",
    "......2....2....",
    "......22..22....",
    ".....22222222...",
    ".....21222212...",
    ".....22222222...",
    "......222222....",
    "......222222....",
    "....22........22",
    "...22.........22",
    "...33.........33",
    "................",
    "................",
],
}
WOLF = {}
for k, art in WOLF_ART.items():
    WOLF[k] = sprite_from_16x16('wolf_' + k, art, 2)
    WOLF[k + 's'] = sprite_small('wolf_' + k + 's', art, 2)

MED = sprite_from_8x8('med', [
    "33333333",
    "3......3",
    "3..22..3",
    "3.2222.3",
    "3..22..3",
    "3......3",
    "33333333",
    "33333333",
], 3)
BULLET = sprite_from_8x8('bullet', [
    "........",
    "........",
    "........",
    "...33...",
    "..3333..",
    "...33...",
    "........",
    "........",
], 3)
HEART_FULL = sprite_from_8x8('heart_full', [
    ".33..33.",
    "33333333",
    "33333333",
    "33333333",
    ".333333.",
    "..3333..",
    "...33...",
    "........",
], 3)
HEART_EMPTY = sprite_from_8x8('heart_empty', [
    ".11..11.",
    "11111111",
    "1......1",
    "1......1",
    ".111111.",
    "..1111..",
    "...11...",
    "........",
], 3)

# ---------------------------------------------------------------- renderer
DIRS = [(0, -1), (1, 0), (0, 1), (-1, 0)]

def render_view(cx, cy, d, gate_open):
    fx, fy = DIRS[d]
    rx, ry = -fy, fx
    img = np.zeros((H, W), np.uint8)
    pal = np.zeros((H, W), np.uint8)
    mask = np.zeros((H, W), bool)
    yarr_all = np.arange(H)
    for x in range(W):
        ta = (x - W / 2 + 0.5) / K
        dx = fx + rx * ta
        dy = fy + ry * ta
        px, py = cx + 0.5, cy + 0.5
        mapx, mapy = int(px), int(py)
        stepx = 1 if dx > 0 else -1
        stepy = 1 if dy > 0 else -1
        tdx = abs(1.0 / dx) if dx != 0 else 1e9
        tdy = abs(1.0 / dy) if dy != 0 else 1e9
        if stepx > 0:
            tmax_x = (mapx + 1 - px) * tdx
        else:
            tmax_x = (px - mapx) * tdx
        if stepy > 0:
            tmax_y = (mapy + 1 - py) * tdy
        else:
            tmax_y = (py - mapy) * tdy
        dist = 0.0
        hitx = hity = 0.0
        side = 0
        hit_type = 0
        for _ in range(40):
            if tmax_x < tmax_y:
                dist = tmax_x
                mapx += stepx
                tmax_x += tdx
                side = 0
            else:
                dist = tmax_y
                mapy += stepy
                tmax_y += tdy
                side = 1
            hitx = px + dx * dist
            hity = py + dy * dist
            hit_type = celltype(mapx, mapy)
            if hit_type == 3 and gate_open:
                hit_type = 0
            if hit_type != 0:
                break
        if hit_type != 0:
            ytop = int(HORIZON - (1.0 - EYE) * K / dist)
            ybot = int(HORIZON + EYE * K / dist)
            ytop = max(0, min(H, ytop))
            ybot = max(0, min(H, ybot))
            if dist < 1.7:
                shade = 2
            elif dist < 2.8:
                shade = 1
            else:
                shade = 0
            var = (int(hitx) + int(hity) + side) % 2
            if hit_type == 1:
                base = [T['ice_lo'], T['ice_md'], T['ice_hi']][shade]
                base2 = [T['ice_lo'], T['ice_md2'], T['ice_hi2']][shade]
                p = 0
            elif hit_type == 2:
                base = [T['rock_lo'], T['rock_md'], T['rock_hi']][shade]
                base2 = base
                p = 2
            elif hit_type == 3:
                base = T['gate_lo'] if shade == 0 else T['gate']
                base2 = base
                p = 1
            elif hit_type == 4:
                base = T['door_lo'] if shade == 0 else T['door']
                base2 = T['glow'] if shade == 2 else base
                p = 3
            elif hit_type == 5:
                base = T['sw_on'] if gate_open else T['sw_off']
                base2 = base
                p = 3
            else:
                base = T['rock_lo']
                base2 = base
                p = 2
            tex = base2 if var else base
            texa = tiles[tex][0]
            # world-anchored texture: vertical coord from z, horizontal from wall coord
            if ybot > ytop:
                ys = np.arange(ytop, ybot)
                z = EYE - (ys - HORIZON) * dist / K
                rowidx = ((z * 8).astype(int) % 8)
                wcoord = hity if side == 0 else hitx
                texx = int(wcoord * 64) % 8
                seam = (wcoord % 1.0)
                if seam < 0.03 or seam > 0.97:
                    texx = (texx + 4) % 8
                course = ((z * 2).astype(int) % 2) * 4
                colidx = (texx + course) % 8
                img[ys, x] = texa[rowidx, colidx]
                pal[ys, x] = p
                mask[ys, x] = True
        # floor and ceiling
        for y in range(H):
            if mask[y, x]:
                continue
            if y < HORIZON:
                f = (HORIZON - y) / K
                if f < 1e-6:
                    continue
                dist_f = EYE / f
                wx = px + dx * dist_f
                wy = py + dy * dist_f
                cxl, cyl = int(wx), int(wy)
                if is_wall(cxl, cyl, gate_open):
                    continue
                if dist_f > 2.8:
                    t = T['cei_lo']
                elif dist_f > 1.7:
                    t = T['cei_md']
                else:
                    t = T['cei_hi']
                ta8 = tiles[t][0]
                img[y, x] = ta8[int(wy * 8) % 8, int(wx * 8) % 8]
                pal[y, x] = 2
            else:
                f = (y - HORIZON) / K
                if f < 1e-6:
                    continue
                dist_f = EYE / f
                wx = px + dx * dist_f
                wy = py + dy * dist_f
                cxl, cyl = int(wx), int(wy)
                if is_wall(cxl, cyl, gate_open):
                    continue
                if 0 <= cyl < MAPH and 0 <= cxl < MAPW and MAP[cyl][cxl] == 'W':
                    ta8 = tiles[T['spike']][0] if (y % 8) >= 5 else tiles[T['pit']][0]
                    img[y, x] = ta8[y % 8, int(wx * 8) % 8]
                    pal[y, x] = 1
                    continue
                if dist_f > 2.8:
                    t = T['flo_lo']
                elif dist_f > 1.7:
                    t = T['flo_md']
                else:
                    t = T['flo_hi']
                ta8 = tiles[t][0]
                img[y, x] = ta8[int(wy * 8) % 8, int(wx * 8) % 8]
                pal[y, x] = 1
    return img, pal

# ---------------------------------------------------------------- quantize
def quantize(img, pal):
    lib = np.stack([t for t, p in tiles])
    libpal = np.array([p for t, p in tiles])
    nt = np.zeros((30, 32), np.uint8)
    at = np.zeros((8, 8), np.uint8)
    cache = {}
    for by in range(30):
        for bx in range(32):
            blk = img[by * 8:by * 8 + 8, bx * 8:bx * 8 + 8]
            p = pal[(by // 2) * 16, (bx // 2) * 16]
            key = (blk.tobytes(), p)
            if key in cache:
                ti = cache[key]
            else:
                best, bi = 1e9, 0
                for i in range(len(lib)):
                    if libpal[i] != p:
                        continue
                    d = (lib[i] != blk).sum()
                    if d < best:
                        best = d
                        bi = i
                ti = bi
                cache[key] = ti
            nt[by, bx] = ti
    for byq in range(8):
        for bxq in range(8):
            v = 0
            for qi, (dy, dx) in enumerate([(0, 0), (0, 2), (2, 0), (2, 2)]):
                yy = min(byq * 4 + dy, 29) * 8
                xx = min(bxq * 4 + dx, 31) * 8
                p = pal[yy, xx] & 3
                v |= p << (2 * qi)
            at[byq, bxq] = v
    return nt, at

def rle(data):
    out = []
    flat = data.reshape(-1)
    n = len(flat)
    i = 0
    while i < n:
        j = i
        while j < n and flat[j] == flat[i] and j - i < 255:
            j += 1
        out.append((flat[i], j - i))
        i = j
    out.append((0, 0))
    return bytes(b for t, c in out for b in (t, c))

# ---------------------------------------------------------------- screens
FONT = {
    'A': "01110 10001 10001 11111 10001 10001 10001",
    'B': "11110 10001 10001 11110 10001 10001 11110",
    'C': "01110 10001 10000 10000 10000 10001 01110",
    'E': "11111 10000 10000 11110 10000 10000 11111",
    'F': "11111 10000 10000 11110 10000 10000 10000",
    'G': "01110 10001 10000 10111 10001 10001 01111",
    'H': "10001 10001 10001 11111 10001 10001 10001",
    'I': "11111 00100 00100 00100 00100 00100 11111",
    'L': "10000 10000 10000 10000 10000 10000 11111",
    'M': "10001 11011 10101 10101 10001 10001 10001",
    'N': "10001 11001 10101 10011 10001 10001 10001",
    'O': "01110 10001 10001 10001 10001 10001 01110",
    'P': "11110 10001 10001 11110 10000 10000 10000",
    'R': "11110 10001 10001 11110 10100 10010 10001",
    'S': "01111 10000 10000 01110 00001 00001 11110",
    'T': "11111 00100 00100 00100 00100 00100 00100",
    'U': "10001 10001 10001 10001 10001 10001 01110",
    'V': "10001 10001 10001 10001 10001 01010 00100",
    'W': "10001 10001 10001 10101 10101 11011 10001",
    ' ': "00000 00000 00000 00000 00000 00000 00000",
}

def draw_text(nt, text, row, col):
    for i, ch in enumerate(text):
        g = FONT.get(ch, FONT[' '])
        rows = g.split()
        for y in range(7):
            for x in range(5):
                if rows[y][x] == '1':
                    tx = col + i * 6 + x
                    ty = row * 8 + y
                    if 0 <= tx < 32 and ty < 240:
                        nt[ty // 8, tx // 8] = T['white']

def render_screen(name):
    nt = np.zeros((30, 32), np.uint8)
    at = np.zeros((8, 8), np.uint8)
    if name == 'title':
        for by in range(30):
            for bx in range(32):
                if by < 8:
                    nt[by, bx] = T['cei_lo']
                elif by < 16:
                    nt[by, bx] = T['ice_lo']
                else:
                    nt[by, bx] = T['flo_lo']
        at[:] = 0
        draw_text(nt, "FROSTHOLLOW", 8, 7)
        draw_text(nt, "MIRA VANE", 11, 9)
        draw_text(nt, "PUSH START", 17, 9)
    elif name == 'clear':
        for by in range(30):
            for bx in range(32):
                nt[by, bx] = T['flo_md'] if by > 20 else T['ice_lo']
        at[:] = 0
        draw_text(nt, "STAGE CLEAR", 10, 8)
        draw_text(nt, "MIRA ESCAPES", 14, 9)
    else:
        for by in range(30):
            for bx in range(32):
                nt[by, bx] = T['pit']
        at[:] = 0
        draw_text(nt, "GAME OVER", 10, 9)
        draw_text(nt, "PUSH START", 14, 9)
    return nt, at

# ---------------------------------------------------------------- main
def pack(a):
    a = np.asarray(a, np.uint8)
    return np.packbits(a & 1, axis=1).tobytes() + np.packbits(a >> 1, axis=1).tobytes()

def main():
    chr_data = b""
    for a, p in tiles:
        chr_data += pack(a)
    for a, p in sp_tiles:
        chr_data += pack(a)
    chr_data = chr_data.ljust(8192, b"\0")
    open("chr.bin", "wb").write(chr_data)

    blobs = []
    offsets = []
    seen = {}
    def add_view(nt, at):
        key = (nt.tobytes(), at.tobytes())
        if key in seen:
            offsets.append(seen[key])
            return
        off = len(blobs)
        seen[key] = off
        offsets.append(off)
        blobs.append(rle(nt) + rle(at))
    walkable = []
    for y in range(MAPH):
        for x in range(MAPW):
            c = MAP[y][x]
            if c not in '#GPWDS':
                walkable.append((x, y))
    for (cx, cy) in walkable:
        for d in range(4):
            for gs in (False, True):
                img, pal = render_view(cx, cy, d, gs)
                nt, at = quantize(img, pal)
                add_view(nt, at)
    for name in ('title', 'clear', 'over'):
        nt, at = render_screen(name)
        add_view(nt, at)

    open("views.bin", "wb").write(b"".join(blobs))
    with open("views.s", "w") as f:
        f.write('.segment "RODATA"\n')
        f.write('viewtab:\n')
        for o in offsets:
            f.write('  .byte $%02x,$%02x\n' % (o & 255, o >> 8))
        f.write('maptab:\n')
        for y in range(MAPH):
            for x in range(MAPW):
                f.write('  .byte %d\n' % celltype(x, y))
        f.write('gmap:\n')
        for y in range(MAPH):
            for x in range(MAPW):
                c = MAP[y][x]
                g = {'#': 1, 'G': 2, 'D': 3, 'S': 4, 'W': 5}.get(c, 0)
                f.write('  .byte %d\n' % g)
        f.write('walktab:\n')
        for (cx, cy) in walkable:
            f.write('  .byte %d,%d\n' % (cx, cy))
        f.write('walkn: .byte %d\n' % len(walkable))
        f.write('views:\n  .incbin "views.bin"\n')
    with open("tileids.inc", "w") as f:
        f.write('; auto-generated tile ids\n')
        for n, i in sorted(sp_index.items()):
            f.write('%s = %d\n' % (n.upper(), i))
    print("views:", len(offsets), "bg tiles:", len(tiles), "sp tiles:", len(sp_tiles))

if __name__ == "__main__":
    main()