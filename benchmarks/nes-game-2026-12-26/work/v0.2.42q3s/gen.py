#!/usr/bin/env python3
"""Pre-renders all 3D views + map data for the NES game. Writes gamedata.bin + preview PNGs.

View encoding (per view):
  22 bytes : per-tile-row floor/ceiling tile id
  96 bytes : per tile-column: b0 = hit<<7 | wall tile id, b1 = y0, b2 = y1 (tile rows)
  specials : sequence of (0xFF, tile, sy0, sy1) for door/gate/switch rows, then 0x00
  48 bytes : attribute table rows 0..5 (each byte = 4 quadrants of 2x2 tiles, palette ids)
"""
import numpy as np, struct, os
from PIL import Image

W, H = 14, 11
rooms = [
 (1,1,2,2),    # A start room
 (1,3,1,4),    # pit corridor (V at 1,3)
 (2,4,6,5),    # hall
 (4,1,7,1),    # north corridor
 (4,2,4,3),    # vertical link
 (8,1,10,2),   # bat den
 (7,4,7,4),    # switch alcove (S at 8,4)
 (4,6,4,6),    # gate passage (G at 4,6)
 (4,7,6,7),    # wolf den
 (7,7,9,7),    # exit corridor
 (2,6,2,7),    # side chamber
 (1,8,2,8),    # bottom-left chamber
]
rows = [list('#' * W) for _ in range(H)]
for (x0, y0, x1, y1) in rooms:
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            rows[y][x] = '.'
def put(x, y, c): rows[y][x] = c
put(1, 1, 'P'); put(1, 3, 'V')
put(5, 1, 'M'); put(2, 7, 'M'); put(8, 7, 'M')
put(8, 4, 'S'); put(4, 6, 'G'); put(10, 7, 'D')
put(9, 1, 'B'); put(6, 4, 'B'); put(5, 7, 'W'); put(4, 7, 'W')
MAP = [''.join(r) for r in rows]

grid = [[0]*W for _ in range(H)]
items, enemies = [], []
door = switch = gate = start = None
pits = []
for y, row in enumerate(MAP):
    for x, c in enumerate(row):
        if c == '#': continue
        grid[y][x] = 1
        if c == 'P': start = (x, y)
        elif c == 'V': grid[y][x] = 2; pits.append((x, y))
        elif c == 'M': items.append((x, y))
        elif c == 'B': enemies.append((x, y, 0))
        elif c == 'W': enemies.append((x, y, 1))
        elif c == 'D': door = (x, y)
        elif c == 'S': switch = (x, y)
        elif c == 'G': gate = (x, y)
for g in (gate, door, switch): grid[g[1]][g[0]] = 0

def passable(nx, ny, go):
    if not (0 <= nx < W and 0 <= ny < H): return False
    if (nx, ny) == gate: return go
    return grid[ny][nx] in (1, 2)

def bfs(gate_open):
    seen = {start}; q = [start]
    while q:
        x, y = q.pop()
        for dx, dy in ((0,-1),(1,0),(0,1),(-1,0)):
            nx, ny = x+dx, y+dy
            if passable(nx, ny, gate_open) and (nx, ny) not in seen:
                seen.add((nx, ny)); q.append((nx, ny))
    return seen

reach = bfs(True)
adj = [(door[0]+dx, door[1]+dy) for dx, dy in ((0,-1),(1,0),(0,1),(-1,0)) if grid[door[1]+dy][door[0]+dx] == 1]
assert any(a in reach for a in adj), "exit unreachable"
for m in items: assert m in reach, m
for e in enemies: assert e[:2] in reach, e
assert not any(a in bfs(False) for a in adj), "gate does not block"
print("map ok: walkable", sum(1 for y in range(H) for x in range(W) if grid[y][x] in (1,2)),
      "start", start, "door", door, "switch", switch, "gate", gate)

# ---------------- painter ----------------
VW, VH = 256, 176          # 32 x 22 tiles; HUD = bottom 8 tile rows
TR, TC = 22, 32            # tile rows / cols of the 3D view
F, CAMH, HOR = 130.0, 0.55, 74
DIRS = [(0,-1),(1,0),(0,1),(-1,0)]
RIGHTS = [(1,0),(0,1),(-1,0),(0,-1)]

T_WALLF = (28, 29, 30)
T_WALLS = (31, 32, 33)
T_FLR_S, T_FLR_M, T_FLR_D = 34, 35, 36
T_CEIL, T_CEIL2 = 37, 38
T_DOOR = 39
T_GATE = 41
T_SW = 43
T_PIT = 45
T_HUD0, T_HUD1, T_HUD2, T_HUD3 = 68, 69, 70, 71
# palette per tile id
def pal_of(t):
    if t < 28: return 3          # font
    if t in (39,40): return 3    # door
    if t in (41,42): return 1    # gate
    if t in (43,44): return 3    # switch
    if t == 45: return 0         # pit
    if 28 <= t <= 33: return 1   # walls
    if 34 <= t <= 36: return 2   # floor
    if t in (37,38): return 0    # ceiling
    return 3

def is_wall(x, y, gate_open):
    if not (0 <= x < W and 0 <= y < H): return True
    if (x, y) == gate: return not gate_open
    return grid[y][x] == 0

_rowtile = np.zeros(TR, np.uint8)
for _r in range(TR):
    yc = _r * 8 + 4
    if yc < HOR - 4:
        dc = (1.0 - CAMH) * F / (HOR - yc)
        _rowtile[_r] = T_CEIL2 if dc < 3.0 else T_CEIL
    elif yc > HOR + 4:
        df = CAMH * F / (yc - HOR)
        _rowtile[_r] = T_FLR_S if df < 2.2 else (T_FLR_M if df < 4.5 else T_FLR_D)
    else:
        _rowtile[_r] = T_FLR_M

def render_tiles(cx, cy, d, gate_open):
    """Returns (rowtile[22], coldata[32*3], specials list, attr[48])."""
    fx, fy = DIRS[d]; rx, ry = RIGHTS[d]
    camx, camy = cx + 0.5, cy + 0.5
    coldata = bytearray()
    specials = bytearray()
    tmap = np.zeros((TR, TC), np.uint8)
    tmap[:] = _rowtile[:, None]
    for c in range(TC):
        px = c * 8 + 4
        lat = (px + 0.5 - 128.0) / F
        dx = fx + rx * lat; dy = fy + ry * lat
        mapx, mapy = int(np.floor(camx)), int(np.floor(camy))
        ddx = abs(1.0/dx) if dx != 0 else 1e9
        ddy = abs(1.0/dy) if dy != 0 else 1e9
        sx = 1 if dx > 0 else -1; sy = 1 if dy > 0 else -1
        sdx = (mapx + 1 - camx) * ddx if dx > 0 else (camx - mapx) * ddx
        sdy = (mapy + 1 - camy) * ddy if dy > 0 else (camy - mapy) * ddy
        hit = False; side = 0; dist = 0
        for _ in range(24):
            if sdx < sdy:
                mapx += sx; dist = sdx; sdx += ddx; side = 0
            else:
                mapy += sy; dist = sdy; sdy += ddy; side = 1
            if dist > 12: break
            if is_wall(mapx, mapy, gate_open):
                hit = True; break
        if not hit:
            coldata += bytes([0, 0, 0]); continue
        band = 0 if dist < 2.5 else (1 if dist < 5.0 else 2)
        base = (T_WALLF if side == 0 else T_WALLS)[band]
        ytop = HOR + (CAMH - 1.0) * F / dist
        ybot = HOR + CAMH * F / dist
        y0 = max(int(np.floor(ytop / 8)), 0)
        y1 = min(int(np.floor(ybot / 8)), TR - 1)
        coldata += bytes([0x80 | base, y0, y1])
        tmap[y0:y1+1, c] = base
        cell = (mapx, mapy)
        if cell in (door, gate, switch):
            hx = camx + dx * dist; hy = camy + dy * dist
            latc = (hy - (mapy + 0.5)) if side == 0 else (hx - (mapx + 0.5))
            if cell == door and abs(latc) < 0.24:
                dt = ybot - 0.88 * (ybot - ytop)
                sy0 = max(int(dt // 8), y0); sy1 = y1
                tmap[sy0:sy1+1, c] = T_DOOR
                specials += bytes([0xFF, c, T_DOOR, sy0, sy1])
            elif cell == gate and abs(latc) < 0.42:
                sy0, sy1 = y0, y1
                tmap[sy0:sy1+1, c] = T_GATE
                specials += bytes([0xFF, c, T_GATE, sy0, sy1])
            elif cell == switch and abs(latc) < 0.28:
                st = ybot - 0.78 * (ybot - ytop)
                sb = ybot - 0.38 * (ybot - ytop)
                sy0 = max(int(st // 8), y0); sy1 = min(int(sb // 8), y1)
                tmap[sy0:sy1+1, c] = T_SW
                specials += bytes([0xFF, c, T_SW, sy0, sy1])
        # pit hole: floor tiles whose world point lies in a pit cell
        pit0 = -1; pit1 = -1
        for r in range(HOR // 8 + 1, TR):
            yr = r * 8 + 4
            if yr <= HOR: continue
            d = CAMH * F / (yr - HOR)
            if d >= dist: continue
            ptx = camx + dx * d; pty = camy + dy * d
            ix, iy = int(np.floor(ptx)), int(np.floor(pty))
            if not (0 <= ix < W and 0 <= iy < H): continue
            if grid[iy][ix] == 2 and tmap[r, c] in (34, 35, 36):
                if pit0 < 0: pit0 = r
                pit1 = r
        if pit0 >= 0:
            tmap[pit0:pit1+1, c] = T_PIT
            specials += bytes([0xFF, c, T_PIT, pit0, pit1])
    specials += bytes([0x00])
    # attribute rows 0..5 (tile rows 0..23): quadrants of 2x2 tiles
    attr = bytearray()
    for ar in range(6):
        for ac in range(8):
            b = 0
            for qr in range(2):
                for qc in range(2):
                    ty = ar * 4 + qr * 2
                    tx = ac * 4 + qc * 2
                    if ty < TR and tx < TC:
                        b |= pal_of(tmap[ty, tx]) << (qr * 2 + qc * 2)
            attr.append(b)
    return bytes(_rowtile), bytes(coldata), bytes(specials), bytes(attr)

def encode_view(rt, cd, sp, at):
    return rt + cd + sp + at

def main():
    views = {}; viewblobs = []; table = {}
    def add_view(key, rt, cd, sp, at):
        blob = encode_view(rt, cd, sp, at)
        h = blob
        if h in views: return views[h]
        off = sum(len(b) for b in viewblobs)
        views[h] = off; viewblobs.append(blob); return off
    for y in range(H):
        for x in range(W):
            if grid[y][x] not in (1, 2): continue
            for d in range(4):
                r0 = render_tiles(x, y, d, False)
                table[(x, y, d, 0)] = add_view(None, *r0)
                r1 = render_tiles(x, y, d, True)
                if encode_view(*r0) != encode_view(*r1):
                    table[(x, y, d, 1)] = add_view(None, *r1)
    total = sum(len(b) for b in viewblobs)
    sizes = sorted((len(b) for b in viewblobs), reverse=True)
    print("unique views:", len(views), "bytes:", total, "max:", sizes[0], "avg:", total//len(views))
    assert total < 20000, "view data too big"

    # ---- font ----
    FONT = {
     'A':"01110 10001 10001 11111 10001 10001 10001",
     'B':"11110 10001 10001 11110 10001 10001 11110",
     'C':"01110 10001 10000 10000 10000 10001 01110",
     'D':"11110 10001 10001 10001 10001 10001 11110",
     'E':"11111 10000 10000 11110 10000 10000 11111",
     'F':"11111 10000 10000 11110 10000 10000 10000",
     'G':"01110 10001 10000 10111 10001 10001 01111",
     'H':"10001 10001 10001 11111 10001 10001 10001",
     'I':"01110 00100 00100 00100 00100 00100 01110",
     'J':"00111 00010 00010 00010 00010 10010 01100",
     'K':"10001 10010 10100 11000 10100 10010 10001",
     'L':"10000 10000 10000 10000 10000 10000 11111",
     'M':"10001 11011 10101 10101 10001 10001 10001",
     'N':"10001 11001 10101 10011 10001 10001 10001",
     'O':"01110 10001 10001 10001 10001 10001 01110",
     'P':"11110 10001 10001 11110 10000 10000 10000",
     'Q':"01110 10001 10001 10001 10101 10010 01101",
     'R':"11110 10001 10001 11110 10100 10010 10001",
     'S':"01111 10000 10000 01110 00001 00001 11110",
     'T':"11111 00100 00100 00100 00100 00100 00100",
     'U':"10001 10001 10001 10001 10001 10001 01110",
     'V':"10001 10001 10001 10001 10001 01010 00100",
     'W':"10001 10001 10001 10101 10101 11011 10001",
     'X':"10001 10001 01010 00100 01010 10001 10001",
     'Y':"10001 10001 01010 00100 00100 00100 00100",
     'Z':"11111 00001 00010 00100 01000 10000 11111",
     ' ':"00000 00000 00000 00000 00000 00000 00000",
     '!':"00100 00100 00100 00100 00100 00000 00100",
    }
    font_tiles = []
    for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ !":
        rr = FONT[ch].split()
        px = np.zeros((8, 8), np.uint8)
        for r in range(7):
            for c in range(5):
                if rr[r][c] == '1': px[r+1, c+2] = 3
        font_tiles.append(px)

    def tile_bytes(px):
        px = np.asarray(px, np.uint8)
        return np.packbits(px & 1, axis=1).tobytes() + np.packbits(px >> 1, axis=1).tobytes()

    y8, x8 = np.mgrid[0:8, 0:8]
    def chk(a, b): return np.where(((x8 + y8) % 2) == 0, a, b)
    brick = np.zeros((8,8), np.uint8)
    brick[3, :] = 1; brick[7, :] = 1; brick[:, 0] = 1; brick[:, 4] = 1
    t3d = []
    t3d.append(np.where(brick > 0, 1, 2))            # 28 WALLF near
    t3d.append(chk(2, 1))                            # 29 WALLF mid
    t3d.append(np.where((x8+y8) % 2 == 0, 1, 0))     # 30 WALLF far
    t3d.append(np.where(y8 % 4 == 2, 1, 2))          # 31 WALLS near (strata)
    t3d.append(chk(2, 1))                            # 32 WALLS mid
    t3d.append(np.where((x8+y8) % 2 == 0, 1, 0))     # 33 WALLS far
    t3d.append(np.where(y8 % 4 == 3, 2, 3))          # 34 FLR_S (snow, blue seams)
    t3d.append(chk(3, 2))                            # 35 FLR_M
    t3d.append(np.where((x8+y8) % 2 == 0, 2, 1))     # 36 FLR_D
    t3d.append(np.zeros((8,8), np.uint8))            # 37 CEIL
    t3d.append(np.where((x8*3+y8*5) % 11 == 0, 1, 0))# 38 CEIL2
    door = np.full((8,8), 3, np.uint8)
    door[0, :] = 2; door[7, :] = 2; door[:, 0] = 2; door[:, 7] = 2
    door[2, 1:7] = 1; door[5, 1:7] = 1
    t3d.append(door)                                 # 39 DOOR
    t3d.append(np.zeros((8,8), np.uint8))            # 40 (unused)
    gate = np.full((8,8), 0, np.uint8)
    gate[:, 1] = 2; gate[:, 4] = 2; gate[:, 6] = 1
    t3d.append(gate)                                 # 41 GATE
    t3d.append(np.zeros((8,8), np.uint8))            # 42 (unused)
    sw = np.full((8,8), 1, np.uint8); sw[1:7, 1:7] = 2; sw[3:5, 3:5] = 3
    t3d.append(sw)                                   # 43 SW
    t3d.append(np.zeros((8,8), np.uint8))            # 44 (unused)
    t3d.append(np.where((x8*5+y8*3) % 13 == 0, 1, 0))# 45 PIT (dark hole)
    t3d.append(np.full((8,8), 0, np.uint8))          # 68 HUD0
    t3d.append(np.full((8,8), 3, np.uint8))          # 69 HUD1
    t3d.append(np.full((8,8), 2, np.uint8))          # 70 HUD2
    t3d.append(np.full((8,8), 1, np.uint8))          # 71 HUD3

    allbg = font_tiles + t3d[:20]
    while len(allbg) < 68: allbg.append(np.zeros((8,8), np.uint8))
    allbg += t3d[20:]
    while len(allbg) < 72: allbg.append(np.zeros((8,8), np.uint8))
    assert len(allbg) == 72

    # ---- write gamedata.bin ----
    hdr = struct.pack("<BBBB", W, H, len(items), len(enemies))
    mapdata = bytes(grid[y][x] for y in range(H) for x in range(W))
    itemsdata = b"".join(struct.pack("<BB", x, y) for x, y in items)
    endata = b"".join(struct.pack("<BBB", x, y, t) for x, y, t in enemies)
    vtab = bytearray()
    for y in range(H):
        for x in range(W):
            for d in range(4):
                for g in range(2):
                    off = table.get((x, y, d, g))
                    vtab += struct.pack("<H", off if off is not None else 0xFFFF)
    vdata = b"".join(viewblobs)
    data = hdr + mapdata + itemsdata + endata + bytes(vtab) + vdata
    assert len(data) < 29000
    open("gamedata.bin", "wb").write(data)
    print("gamedata.bin:", len(data), "bytes")

    # ---- CHR background (tiles 0..71 -> first 72*16 bytes; sprites.py fills the rest) ----
    chr_out = bytearray()
    for t in allbg: chr_out += tile_bytes(t)
    open("chr_bg.bin", "wb").write(bytes(chr_out))
    np.save("/tmp/allbg.npy", np.stack(allbg))

    # ---- previews ----
    os.makedirs("preview", exist_ok=True)
    PAL = [(0,0,0),(40,40,140),(120,120,200),(235,235,255)]
    PALP = [
      [(0,0,0),(10,10,60),(10,10,60),(40,40,140)],
      [(0,0,0),(10,10,60),(40,40,140),(120,120,200)],
      [(0,0,0),(40,40,140),(120,120,200),(255,255,255)],
      [(0,0,0),(90,10,10),(200,40,40),(255,255,255)],
    ]
    for (cx, cy, d, g) in [(start[0], start[1], 1, 0), (4, 4, 2, 0), (7, 4, 1, 0), (9, 7, 1, 0), (1, 2, 2, 0)]:
        if (cx, cy, d, g) not in table: continue
        rt, cd, sp, at = render_tiles(cx, cy, d, bool(g))
        tmap = np.zeros((TR, TC), np.uint8)
        tmap[:] = np.frombuffer(rt, np.uint8)[:, None]
        for c in range(TC):
            b0, y0, y1 = cd[c*3], cd[c*3+1], cd[c*3+2]
            if b0 & 0x80: tmap[y0:y1+1, c] = b0 & 0x7F
        i = 0
        while sp[i] == 0xFF:
            c, t, sy0, sy1 = sp[i+1], sp[i+2], sp[i+3], sp[i+4]
            tmap[sy0:sy1+1, c] = t
            i += 5
        img = np.zeros((VH, VW, 3), np.uint8)
        for r in range(TR):
            for c in range(TC):
                t = tmap[r, c]
                px = allbg[t]
                p = pal_of(t)
                for yy in range(8):
                    for xx in range(8):
                        v = px[yy, xx]
                        img[r*8+yy, c*8+xx] = PALP[p][v]
        Image.fromarray(img).save(f"preview/view_{cx}_{cy}_{d}_{g}.png")
    print("previews written")

if __name__ == '__main__':
    main()