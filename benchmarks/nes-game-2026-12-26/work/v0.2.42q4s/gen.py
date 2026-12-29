#!/usr/bin/env python3
"""Generates ROM assets for FROSTBOUND: CHR, packed UNROM view banks, tables, previews."""
import numpy as np
from PIL import Image

MAPW, MAPH = 17, 13
WALL, FLOOR, PIT, GATE, SW = 0, 1, 2, 3, 4

# ---------------- map ----------------
g = [[WALL] * MAPW for _ in range(MAPH)]
def rect(x0, y0, x1, y1):
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            g[y][x] = FLOOR
rect(1, 1, 3, 3)      # start room
rect(8, 1, 14, 5)     # great hall
rect(1, 4, 1, 8)      # west corridor
rect(1, 9, 5, 11)     # south room
rect(2, 7, 7, 7)      # mid corridor
rect(7, 5, 7, 7)      # link mid->hall
rect(8, 7, 15, 7)     # east corridor
rect(12, 6, 12, 6)    # link hall->east
rect(10, 9, 15, 11)   # SE room
rect(12, 8, 12, 8)    # link east->SE
rect(6, 9, 8, 9)      # link south->SE
rect(4, 2, 7, 2)      # pit corridor (start->hall)
rect(15, 3, 15, 5)    # exit corridor
g[2][6] = PIT
g[4][15] = GATE
g[8][10] = SW
TRIG = (10, 9)
START = (2, 2)
EXIT = (15, 5)
MEDS = [(1, 11), (14, 10)]
ENEM = [(10, 2, 0), (13, 3, 0), (3, 10, 0), (12, 10, 1), (5, 7, 1)]
DIRS = [(1, 0), (0, 1), (-1, 0), (0, -1)]

def passable(x, y, gate_open):
    if not (0 <= x < MAPW and 0 <= y < MAPH): return False
    c = g[y][x]
    return c == FLOOR or c == PIT or (c == GATE and gate_open)

def bfs(gate_open):
    seen = {START}; q = [START]
    while q:
        x, y = q.pop()
        for dx, dy in DIRS:
            n = (x + dx, y + dy)
            if passable(*n, gate_open) and n not in seen:
                seen.add(n); q.append(n)
    return seen
r0, r1 = bfs(False), bfs(True)
assert EXIT in r1 and TRIG in r0
for m in MEDS: assert m in r0
for e in ENEM: assert (e[0], e[1]) in r0
print("cells closed:", len(r0), "open:", len(r1))

DOORF = {}
for dx, dy in DIRS:
    wx, wy = EXIT[0] + dx, EXIT[1] + dy
    if 0 <= wx < MAPW and 0 <= wy < MAPH and g[wy][wx] == WALL:
        DOORF[(wx, wy)] = DIRS.index((-dx, -dy))

# ---------------- palettes ----------------
BG = (0, 0, 0)
PALS = [
    [(252, 252, 252), (188, 204, 228), (124, 148, 184)],
    [(164, 188, 220), (108, 132, 172), (56, 72, 108)],
    [(84, 96, 132), (48, 56, 88), (24, 28, 52)],
    [(240, 190, 60), (200, 56, 40), (120, 32, 24)],
]

# ---------------- renderer ----------------
HORIZON, F, FX, CAMH = 100, 190, 150, 0.62
CC = np.array(g, np.int32)
B4 = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0 - 0.5)
BAYER = np.tile(B4, (60, 64))[:, :, None].astype(np.float32)

def render_view(cx, cy, d, gate_open):
    fx, fy = DIRS[d]
    rx, ry = fy, -fx
    xs = np.arange(256)
    a = (xs + 0.5 - 128) / FX
    dirx = fx + a * rx
    diry = fy + a * ry
    px, py = cx + 0.5, cy + 0.5
    mapx = np.full(256, cx, np.int32); mapy = np.full(256, cy, np.int32)
    dx = np.where(dirx == 0, 1e9, np.abs(1.0 / dirx)).astype(np.float32)
    dy = np.where(diry == 0, 1e9, np.abs(1.0 / diry)).astype(np.float32)
    sx = np.where(dirx < 0, -1, 1); sy = np.where(diry < 0, -1, 1)
    tmaxx = np.where(dirx > 0, (mapx + 1 - px) * dx, (px - mapx) * dx).astype(np.float32)
    tmaxy = np.where(diry > 0, (mapy + 1 - py) * dy, (py - mapy) * dy).astype(np.float32)
    hit = np.zeros(256, bool); dist = np.full(256, 60.0, np.float32)
    hside = np.zeros(256, np.int32); hcx = np.zeros(256, np.int32); hcy = np.zeros(256, np.int32)
    for _ in range(48):
        stepx = tmaxx <= tmaxy
        tmaxx = np.where(stepx, tmaxx + dx, tmaxx)
        tmaxy = np.where(~stepx, tmaxy + dy, tmaxy)
        mapx = np.where(stepx, mapx + sx, mapx)
        mapy = np.where(~stepx, mapy + sy, mapy)
        t = np.where(stepx, tmaxx - dx, tmaxy - dy)
        cval = CC[np.clip(mapy, 0, MAPH - 1), np.clip(mapx, 0, MAPW - 1)]
        solid = ((cval == WALL) | ((cval == GATE) & (not gate_open)) | (cval == SW)) & (hit == 0) & (t < 60)
        hit |= solid
        dist = np.where(solid, t, dist)
        hside = np.where(solid, stepx.astype(np.int32), hside)
        hcx = np.where(solid, mapx, hcx); hcy = np.where(solid, mapy, hcy)
        if hit.all(): break
    t = np.maximum(dist, 0.05)
    top = HORIZON - (1 - CAMH) * F / t
    bot = HORIZON + CAMH * F / t
    yy = np.arange(240)[:, None].astype(np.float32)
    xx = np.arange(256)[None, :].astype(np.float32)
    wallm = (yy >= top[None, :]) & (yy < bot[None, :])
    tfloor = CAMH * F / np.maximum(yy - HORIZON, 0.5)
    tceil = (1 - CAMH) * F / np.maximum(HORIZON - yy, 0.5)
    wxf = px + dirx[None, :] * tfloor
    wyf = py + diry[None, :] * tfloor
    fcx = np.floor(wxf).astype(np.int64); fcy = np.floor(wyf).astype(np.int64)
    fcc = CC[np.clip(fcy, 0, MAPH - 1), np.clip(fcx, 0, MAPW - 1)]
    wxc = px + dirx[None, :] * tceil
    wyc = py + diry[None, :] * tceil
    def hsh(ax, ay):
        return (((ax * 73856093) ^ (ay * 19349663)) % 97) / 97.0
    shf = np.clip(1.15 - tfloor * 0.16, 0.25, 1.0)
    shade = shf * (0.92 + 0.16 * hsh(fcx, fcy))
    flo = np.array([235, 240, 250], np.float32) * shade[..., None]
    u = wxf - fcx; v = wyf - fcy
    pitm = fcc == PIT
    spike = ((np.floor(u * 4) + np.floor(v * 4)) % 2 == 0) & (v > 0.35) & (v < 0.8)
    flo = np.where(pitm[..., None], np.where(spike[..., None],
                   np.array([120, 130, 150], np.float32), np.array([8, 10, 22], np.float32)), flo)
    gatm = fcc == GATE
    grate = ((u * 4) % 1.0 < 0.3) | ((v * 4) % 1.0 < 0.3)
    flo = np.where(gatm[..., None], np.where(grate[..., None],
                   np.array([150, 160, 190], np.float32), np.array([40, 46, 70], np.float32)), flo)
    trig = (fcx == TRIG[0]) & (fcy == TRIG[1])
    flo = np.where(trig[..., None] & (((np.floor(u * 2) + np.floor(v * 2)) % 2) == 0)[..., None],
                   np.array([240, 190, 60], np.float32), flo)
    shc = np.clip(0.9 - tceil * 0.13, 0.15, 0.8)
    hc = hsh(np.floor(wxc).astype(np.int64), np.floor(wyc).astype(np.int64))
    ceil = np.array([70, 80, 112], np.float32) * (shc * (0.85 + 0.3 * hc))[..., None]
    shw = np.clip(1.2 - t * 0.17, 0.3, 1.0)
    sideb = np.where(hside == 0, 0.8, 1.0)
    hw = hsh(hcx, hcy)
    wallc = np.array([150, 172, 208], np.float32) * (shw * sideb * (0.9 + 0.2 * hw))[..., None]
    mort = ((yy % 20) < 2) | (((xx + (yy // 20) * 10) % 40) < 2)
    wallc = np.where(mort[..., None], wallc * 0.72, wallc)
    colf = np.zeros((240, 256, 3), np.float32)
    zt = np.clip((bot[None, :] - yy) / np.maximum(bot - top, 1)[None, :], 0, 1)
    for i in range(256):
        if not hit[i]: continue
        c = g[hcy[i]][hcx[i]]
        wu = (py + t[i] * diry[i]) % 1.0 if hside[i] == 0 else (px + t[i] * dirx[i]) % 1.0
        if c == SW and 0.28 <= wu <= 0.72:
            col = np.array([240, 190, 60], np.float32)
            inset = ((0.33 <= wu <= 0.67) & (zt[:, i] >= 0.32) & (zt[:, i] <= 0.68))[:, None]
            col = np.where(inset, np.array([200, 56, 40], np.float32), col)
            dot = ((zt[:, i] >= 0.44) & (zt[:, i] <= 0.56) & (0.44 <= wu <= 0.56))[:, None]
            col = np.where(dot, np.array([252, 252, 252], np.float32), col)
            colf[:, i] = col
        elif c == GATE:
            bar = (wu * 7) % 1.0 < 0.38
            col = np.array([130, 142, 170], np.float32) if bar else np.array([10, 12, 24], np.float32)
            m = ((zt[:, i] < 0.08) | (zt[:, i] > 0.92))[:, None]
            col = np.where(m, np.array([90, 100, 130], np.float32), col)
            colf[:, i] = col
        elif (hcx[i], hcy[i]) in DOORF and 0.22 <= wu <= 0.78 and zt[:, i] <= 0.84:
            col = np.array([88, 50, 22], np.float32)
            inner = (0.27 <= wu <= 0.73)[:, None]
            col = np.where(inner, np.array([128, 76, 36], np.float32), col)
            hnd = (0.62 <= wu <= 0.70)[:, None]
            col = np.where(hnd, np.array([240, 190, 60], np.float32), col)
            colf[:, i] = col
    img = np.where(wallm[..., None], wallc + colf, np.where((yy >= HORIZON)[..., None], flo, ceil))
    return np.clip(img, 0, 255)

# ---------------- quantize ----------------
TILELIB = {}
def tile_bytes(px):
    px = np.asarray(px, np.uint8).reshape(8, 8)
    return np.packbits(px & 1, axis=1).tobytes() + np.packbits(px >> 1, axis=1).tobytes()

def quantize2(img):
    dith = img + BAYER * 30
    idxs, errs = [], []
    for p in range(4):
        cols = np.array([BG] + PALS[p], np.float32)
        d = ((dith[..., None, :] - cols) ** 2).sum(-1)
        idxs.append(d.argmin(-1)); errs.append(d.min(-1))
    E = np.stack(errs).reshape(4, 30, 8, 32, 8).sum((2, 4))   # 4,30,32
    I = np.stack(idxs).reshape(4, 30, 8, 32, 8)
    best = E.argmin(0)
    tiles = np.zeros((30, 32), np.int32); pal = np.zeros((30, 32), np.int32)
    rows = np.arange(30)[:, None]; colsn = np.arange(32)[None, :]
    pix = I[best, rows, :, colsn, :].transpose(0, 2, 1, 3).reshape(30, 32, 8, 8)
    pal[:] = best
    for tr in range(30):
        for tc in range(32):
            tb = tile_bytes(pix[tr, tc])
            ti = TILELIB.get(tb)
            if ti is None:
                ti = len(TILELIB)
                if ti >= 256:
                    ti = 0  # overflow: reuse tile 0 (should not happen)
                else:
                    TILELIB[tb] = ti
            tiles[tr, tc] = ti
    attrs = np.zeros((8, 8), np.int32)
    for ar in range(8):
        for ac in range(8):
            v = 0
            for q in range(4):
                tr, tc = ar * 2 + q // 2, ac * 2 + q % 2
                if tr < 30: v |= int(pal[tr, tc]) << (2 * q)
            attrs[ar, ac] = v
    return tiles, attrs

def rle(data):
    out = bytearray(); i = 0; n = len(data)
    while i < n:
        v = data[i]; c = 1
        while i + c < n and data[i + c] == v and c < 255: c += 1
        out.append(v); out.append(c - 1); i += c
    return bytes(out)

# ---------------- font / text screens ----------------
FONT = {
 'A': ".###.,#...#,#...#,#####,#...#,#...#,#...#",
 'B': "####.,#...#,#...#,####.,#...#,#...#,####.",
 'C': ".####,#....,#....,#....,#....,#....,.####",
 'D': "####.,#...#,#...#,#...#,#...#,#...#,####.",
 'E': "#####, #...., #...., ###.., #...., #...., #####",
 'F': "#####, #...., #...., ###.., #...., #...., #....",
 'G': ".####,#....,#....,#..##,#...#,#...#,.####",
 'I': "#####, ..#.., ..#.., ..#.., ..#.., ..#.., #####",
 'K': "#...#,#..#.,#.#..,##...,#.#..,#..#.,#...#",
 'L': "#....,#....,#....,#....,#....,#....,#####",
 'M': "#...#,##.##,#.#.#,#.#.#,#...#,#...#,#...#",
 'N': "#...#,##..#,#.#.#,#..##,#...#,#...#,#...#",
 'O': ".###.,#...#,#...#,#...#,#...#,#...#,.###.",
 'P': "####.,#...#,#...#,####.,#....,#....,#....",
 'R': "####.,#...#,#...#,####.,#.#..,#..#.,#...#",
 'S': ".####,#....,#....,.###.,....#,....#,####.",
 'T': "#####, ..#.., ..#.., ..#.., ..#.., ..#.., ..#..",
 'U': "#...#,#...#,#...#,#...#,#...#,#...#,.###.",
 'V': "#...#,#...#,#...#,#...#,#...#,.#.#.,..#..",
 'Y': "#...#,#...#,.#.#.,..#..,..#..,..#..,..#..",
 '1': "..#..,.##..,#.#..,..#..,..#..,..#..,###",
 '-': ".....,.....,.....,#####",
 ' ': "....,....,....,....,....,....,....",
}
def draw_text(img, s, x, y, col, sc=2):
    a = np.asarray(img); cx = x
    for ch in s:
        gl = FONT.get(ch, FONT[' ']).split(',')
        for ry, row in enumerate(gl):
            for rx, c in enumerate(row):
                if c == '#':
                    for dy in range(sc):
                        for dx in range(sc):
                            yy, xx = y + ry * sc + dy, cx + rx * sc + dx
                            if 0 <= yy < 240 and 0 <= xx < 256: a[yy, xx] = col
        cx += 6 * sc
    return a

def render_text_screen(word):
    img = np.zeros((240, 256, 3), np.float32)
    yy = np.arange(240)[:, None]
    img[:] = np.array([16, 20, 40]) + (yy / 240.0 * 30)[..., None]
    rng = np.random.default_rng(1)
    img[rng.random((240, 256)) < 0.02] = [180, 190, 220]
    img = draw_text(img, word, 128 - len(word) * 6, 100, (252, 252, 252), 2)
    img = draw_text(img, "PRESS START", 128 - 11 * 6, 150, (240, 190, 60), 1)
    return img

def render_title():
    img = render_view(START[0], START[1], 0, False) * 0.45
    img = draw_text(img, "FROSTBOUND", 128 - 10 * 8, 48, (200, 230, 255), 2)
    img = draw_text(img, "NADIA FROST", 128 - 11 * 6, 90, (240, 190, 60), 1)
    img = draw_text(img, "STAGE 1 - ICE CAVERN", 128 - 19 * 6, 106, (188, 204, 228), 1)
    img = draw_text(img, "PRESS START", 128 - 11 * 6, 170, (252, 252, 252), 1)
    return img

# ---------------- sprites (placeholder until sprites.py) ----------------
def build_sprites():
    import sprites
    return sprites.build()

# ---------------- main ----------------
def main():
    import json, sys
    views = []
    for cy in range(MAPH):
        for cx in range(MAPW):
            if g[cy][cx] in (FLOOR, PIT):
                for d in range(4):
                    views.append((cx, cy, d))
    print("map views:", len(views))
    imgs = {}
    for i, v in enumerate(views):
        imgs[v] = render_view(*v, False)
        if i % 60 == 0: print("rendered", i, flush=True)
    viewdata = []
    tab = [None] * (MAPW * MAPH * 4)
    for i, v in enumerate(views):
        tiles, attrs = quantize2(imgs[v])
        viewdata.append(rle(tiles.reshape(-1).astype(np.uint8).tobytes() +
                            attrs.reshape(-1).astype(np.uint8).tobytes()))
        tab[(v[1] * MAPW + v[0]) * 4 + v[2]] = i
    gtab = [None] * (MAPW * MAPH * 4)
    nopen = 0
    gx, gy = 15, 4  # gate cell
    for i, v in enumerate(views):
        cx, cy, d = v
        fx, fy = DIRS[d]; rx, ry = fy, -fx
        dx, dy = gx + 0.5 - (cx + 0.5), gy + 0.5 - (cy + 0.5)
        fwd = dx * fx + dy * fy
        lat = dx * rx + dy * ry
        if fwd <= 0 or abs(lat) > fwd * 1.2 + 1.5:
            continue
        img2 = render_view(*v, True)
        if np.abs(img2 - imgs[v]).mean() > 1.0:
            tiles, attrs = quantize2(img2)
            viewdata.append(rle(tiles.reshape(-1).astype(np.uint8).tobytes() +
                                attrs.reshape(-1).astype(np.uint8).tobytes()))
            gtab[(v[1] * MAPW + v[0]) * 4 + v[2]] = len(viewdata) - 1
            nopen += 1
    print("gate-sensitive views:", nopen)
    specials = [render_title(), render_text_screen("GAME OVER"), render_text_screen("STAGE CLEAR")]
    for s in specials:
        tiles, attrs = quantize2(s)
        viewdata.append(rle(tiles.reshape(-1).astype(np.uint8).tobytes() +
                            attrs.reshape(-1).astype(np.uint8).tobytes()))
    print("total views:", len(viewdata), "tiles:", len(TILELIB))
    assert len(TILELIB) <= 256, "too many tiles: %d" % len(TILELIB)
    bank = 0; off = 0; packed = []
    for blob in viewdata:
        ln = 2 + len(blob)
        if off + ln > 16384: bank += 1; off = 0
        packed.append((bank, off, blob)); off += ln
    nbanks = bank + 1
    print("banks for views:", nbanks)
    assert nbanks <= 64
    with open("views.bin", "wb") as f:
        f.write(b"\0" * (nbanks * 16384))
        for b, o, blob in packed:
            f.seek(b * 16384 + o)
            f.write(bytes([len(blob) & 255, len(blob) >> 8]) + blob)
    def tabbytes(t):
        out = bytearray()
        for e in t:
            if e is None: out += b"\xff\xff\xff"
            else:
                b, o, _ = packed[e]
                out += bytes([b, o & 255, o >> 8])
        return bytes(out)
    open("viewtab.bin", "wb").write(tabbytes(tab))
    open("gatetab.bin", "wb").write(tabbytes(gtab))
    st = bytearray()
    for i in range(3):
        b, o, _ = packed[len(viewdata) - 3 + i]
        st += bytes([b, o & 255, o >> 8])
    open("spectab.bin", "wb").write(bytes(st))
    chrout = bytearray(8192)
    for tb, ti in TILELIB.items():
        chrout[ti * 16:(ti + 1) * 16] = tb
    chrout[4096:] = build_sprites()
    open("chr.bin", "wb").write(bytes(chrout))
    json.dump(dict(nbanks=nbanks, nviews=len(viewdata)), open("meta.json", "w"))
    # ---- selected nametables for the NROM demo (title + 2 cells x 4 dirs) ----
    sel = [quantize2(render_title())]
    for d in range(4):
        sel.append(quantize2(render_view(2, 2, d, False)))
    for d in range(4):
        sel.append(quantize2(render_view(11, 3, d, False)))
    with open("ntsel.bin", "wb") as f:
        for tiles, attrs in sel:
            f.write(tiles.reshape(-1).astype(np.uint8).tobytes())
            f.write(attrs.reshape(-1).astype(np.uint8).tobytes())
    print("ntsel.bin:", len(sel), "views x 1024 bytes")
    for name, v in [("v_start", (START[0], START[1], 0)), ("v_hall", (11, 3, 1)),
                    ("v_pit", (4, 2, 0)), ("v_gate", (13, 3, 0)), ("v_sw", (10, 10, 3))]:
        Image.fromarray(imgs[v].astype(np.uint8)).save("prev_%s.png" % name)
    Image.fromarray(specials[0].astype(np.uint8)).save("prev_title.png")
    print("done")

if __name__ == "__main__":
    main()