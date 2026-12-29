#!/usr/bin/env python3
"""Pre-renderer for FROSTBOUND: raycasts the cave map into NES views,
builds the CHR tile library + RLE-compressed nametables -> build/views.inc,
build/chr.bin. Views are rendered per cell x direction x sub-position and
deduplicated by content."""
import os, math
import numpy as np
from collections import deque
from PIL import Image, ImageDraw, ImageFont

W, H = 256, 240
OUT = "build"
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- map
MAP = [
"################",
"################",
"########...S.###",
"########.....###",
"########..######",
"########..######",
"#######....#####",
"#######....G._.#",
"#######....#..##",
"#..........##..D",
"#..........##..#",
"################",
]
MH, MW = len(MAP), len(MAP[0])
assert all(len(r) == MW for r in MAP)

# material codes
ICE, ROCK, GATE, FLOOR, CEIL, PIT, DOOR, SWITCH, HUD, BG, TEXT = range(11)
MAT_PAL = np.array([2, 0, 1, 1, 2, 2, 3, 3, 3, 2, 2], dtype=np.uint8)
# (index 0 unused)

def build_maparr(replace_gate=False):
    a = np.zeros((MH, MW), dtype=np.uint8)
    for y in range(MH):
        for x in range(MW):
            c = MAP[y][x]
            if c == '#':
                # coherent large-scale patches: ice near entrance, rock deeper
                h = math.sin(x*0.55) + math.cos(y*0.75) + 0.3*math.sin(x*1.7+y*1.3)
                a[y, x] = ICE if h > 0.15 else ROCK
            elif c == 'G': a[y, x] = FLOOR if replace_gate else GATE
            elif c == '.': a[y, x] = FLOOR
            elif c == 'S': a[y, x] = SWITCH
            elif c == '_': a[y, x] = PIT
            elif c == 'D': a[y, x] = DOOR
    return a

MAPA = build_maparr(False)
MAPO = build_maparr(True)
BLOCK = np.isin(MAPA, [ICE, ROCK, GATE, DOOR])
BLOCKO = np.isin(MAPO, [ICE, ROCK, GATE, DOOR])

# connectivity check
def check_conn():
    seen = {(2, 10)}
    q = deque([(2, 10)])
    while q:
        x, y = q.popleft()
        for dx, dy in ((1,0),(-1,0),(0,1),(0,-1)):
            nx, ny = x+dx, y+dy
            if 0 <= nx < MW and 0 <= ny < MH and MAP[ny][nx] not in '#G' and (nx, ny) not in seen:
                seen.add((nx, ny)); q.append((nx, ny))
    for target in ((14,9), (11,2), (12,7), (14,7)):
        if target not in seen: print("WARN: unreachable", target)
    print("reachable cells:", len(seen))
check_conn()

# ---------------------------------------------------------------- palettes
PAL = [
    [(0x18,0x20,0x50),(0x48,0x78,0xC0),(0xB8,0xD8,0xF8)],  # 0 ice wall
    [(0x30,0x28,0x28),(0x68,0x58,0x50),(0xA8,0x98,0x88)],  # 1 rock / gate
    [(0x10,0x18,0x28),(0x38,0x48,0x60),(0x78,0x88,0xA0)],  # 2 floor/ceiling/text
    [(0x20,0x08,0x08),(0xC8,0x30,0x20),(0xF8,0xD8,0x20)],  # 3 accent
]

# ---------------------------------------------------------------- sprite art
A = {}
def art(name, rows):
    rows = [r.ljust(16,'.')[:16] for r in rows]
    assert len(rows) == 16, name
    A[name] = rows

art('hero_stand', [
"......hhhh......",
".....hhhhhh.....",
".....hhhhhh.....",
".....hhhhhh.....",
".....hhhhhh.....",
"....tttttttt....",
"....ttthhttt....",
"...sttthhtts....",
"...sttthhtts....",
"...sttthhtts....",
"....ttpppptt....",
"....pppppppp....",
"....ppp..ppp....",
"....ppp..ppp....",
"....bbb..bbb....",
"....bbb..bbb...."])
art('hero_walk1', [
"......hhhh......",
".....hhhhhh.....",
".....hhhhhh.....",
".....hhhhhh.....",
".....hhhhhh.....",
"....tttttttt....",
"....ttthhttt....",
"...sttthhtts....",
"...sttthhtts....",
"...sttthhtts....",
"....ttpppptt....",
"....pppppppp....",
"....ppp..ppp....",
"...ppp....pp....",
"...bbb....pp....",
"...bbb.........."])
art('hero_walk2', [
"......hhhh......",
".....hhhhhh.....",
".....hhhhhh.....",
".....hhhhhh.....",
".....hhhhhh.....",
"....tttttttt....",
"....ttthhttt....",
"...sttthhtts....",
"...sttthhtts....",
"...sttthhtts....",
"....ttpppptt....",
"....pppppppp....",
"....ppp..ppp....",
"....pp...ppp....",
"....pp...bbb....",
"..........bbb..."])
art('hero_jump', [
"......hhhh......",
".....hhhhhh.....",
".....hhhhhh.....",
".....hhhhhh.....",
".....hhhhhh.....",
"....tttttttt....",
"....ttthhttt....",
"...sttthhtts....",
"...sttthhtts....",
"...sttthhtts....",
"....ttpppptt....",
"....pppppppp....",
"....ppp..ppp....",
"....pp....pp....",
"....bbb..bbb....",
"................"])
art('hero_shoot', [
"......hhhh......",
".....hhhhhh.....",
".....hhhhhh.....",
".....hhhhhh.....",
".....hhhhhh.....",
"....tttttttt..gg",
"....ttthhttt...g",
"...sttthhtts....",
"...sttthhtts....",
"...sttthhtts....",
"....ttpppptt....",
"....pppppppp....",
"....ppp..ppp....",
"....ppp..ppp....",
"....bbb..bbb....",
"....bbb..bbb...."])
art('bat_a', [
"................",
".b............b.",
".bb..........bb.",
".bbb...rr...bbb.",
".bbbb..rr..bbbb.",
"..bbbbbbbbbbbb..",
"...bbbbbbbbbb...",
"....bbbbbbbb....",
".....bb..bb.....",
"................",
"................",
"................",
"................",
"................",
"................",
"................"])
art('bat_b', [
"................",
"................",
".b............b.",
".bb..........bb.",
".bbb...rr...bbb.",
"..bbbb..rr..bbbb",
"...bbbbbbbbbbbb.",
"....bbbbbbbbbb..",
".....bb....bb...",
"................",
"................",
"................",
"................",
"................",
"................",
"................"])
art('wolf_a', [
"................",
".d............d.",
".dd..........dd.",
".ddd........ddd.",
"..dddddddddddd..",
"..ddrddwwddrdd..",
"..ddddwwwwdddd..",
"...ddddwwdddd...",
"...dddddddddd...",
"...ddd....ddd...",
"...ddd....ddd...",
"...dd......dd...",
"....d......d....",
"................",
"................",
"................"])
art('wolf_b', [
"................",
".d............d.",
".dd..........dd.",
".ddd........ddd.",
"..dddddddddddd..",
"..ddrddwwddrdd..",
"..ddddwwwwdddd..",
"...ddddwwdddd...",
"...dddddddddd...",
"...ddd....ddd...",
"..ddd......ddd..",
"..dd........dd..",
".dd..........dd.",
"................",
"................",
"................"])
art('medkit', [
"................",
"................",
"....wwwwwwww....",
"...wwwwwwwwww...",
"...wwwrrwwww....",
"...wwwrrwwww....",
"...wwrrrrwwww...",
"...wwwrrwwww....",
"...wwwrrwwww....",
"...wwwwwwwwww...",
"....wwwwwwww....",
"................",
"................",
"................",
"................",
"................"])
art('flash', [
"................",
"................",
"................",
"................",
"................",
"................",
"......y..y......",
".......yy.......",
"......ywwy......",
".......yy.......",
"......y..y......",
"................",
"................",
"................",
"................",
"................"])

SPR_PAL = {
    'hero': [(0,0,0),(0x50,0x30,0x18),(0x20,0x88,0x88),(0xF8,0xC0,0x90)],
    'enemy': [(0,0,0),(0x38,0x28,0x20),(0xC8,0x30,0x20),(0xB8,0xA8,0x98)],
    'med': [(0,0,0),(0xF8,0xF8,0xF8),(0xC8,0x20,0x20),(0xA0,0xA0,0xA0)],
    'fx': [(0,0,0),(0xF8,0xD8,0x20),(0xF8,0xF8,0xF8),(0xF8,0x80,0x10)],
}
SPR_CHAR = {'hero':{'h':1,'t':2,'s':3,'p':1,'b':1,'g':3},
            'bat':{'b':1,'r':2}, 'wolf':{'d':1,'w':3,'r':2},
            'med':{'w':1,'r':2}, 'flash':{'y':1,'w':2}}

def scale_art(rows, size):
    out = [['.'*16 for _ in range(16)] for _ in range(16)]
    off = (16 - size)//2
    for y in range(size):
        for x in range(size):
            out[off+y][off+x] = rows[y*16//size][x*16//size]
    return out

# ---------------------------------------------------------------- CHR build
chr_tiles = [bytearray(64) for _ in range(256)]
SPR_BASE = 128

def determ_hash(s):
    h = 5381
    for ch in s.encode():
        h = (h*33 + ch) & 0xffffffff
    return h

def shade_tile(level):
    rows = []
    ci = level
    for y in range(8):
        rows.append('0123'[ci] * 8)
    return rows

def noise_tile(level, seed):
    rows = [list(r) for r in shade_tile(level)]
    import random
    rnd = random.Random(seed)
    for i in range(rnd.randint(3,7)):
        x, y = rnd.randrange(8), rnd.randrange(8)
        rows[y][x] = '0123'[max(0, int(rows[y][x]) - 1)]
    return [''.join(r) for r in rows]

def write_tile(idx, rows):
    t = chr_tiles[idx]
    for y in range(8):
        for x in range(8):
            t[y*8+x] = int(rows[y][x])

MAT_TILES = {}
nxt = 0
for mat in range(11):
    ids = []
    for lev in range(4):
        write_tile(nxt, shade_tile(lev))
        ids.append(nxt); nxt += 1
    MAT_TILES[mat] = ids
BG_N = nxt
assert BG_N <= SPR_BASE, "bg tiles overflow"

def put_tile16(idx, rows16, pal, charmap):
    for by in range(2):
        for bx in range(2):
            rows = [r[bx*8:(bx+1)*8] for r in rows16[by*8:(by+1)*8]]
            t = chr_tiles[idx + by*2 + bx]
            for y in range(8):
                for x in range(8):
                    c = rows[y][x]
                    if c == '.': continue
                    t[y*8+x] = charmap.get(c, 0)

SPR = {}
def add_spr16(name, rows16, palkey, charkey):
    global SPR_BASE
    put_tile16(SPR_BASE, rows16, SPR_PAL[palkey], SPR_CHAR[charkey])
    SPR[name] = SPR_BASE
    SPR_BASE += 4
add_spr16('hero_stand', A['hero_stand'], 'hero', 'hero')
add_spr16('hero_walk1', A['hero_walk1'], 'hero', 'hero')
add_spr16('hero_walk2', A['hero_walk2'], 'hero', 'hero')
add_spr16('hero_jump', A['hero_jump'], 'hero', 'hero')
add_spr16('hero_shoot', A['hero_shoot'], 'hero', 'hero')
for sz, suf in ((16,'16'),(12,'12'),(8,'8')):
    add_spr16('bat_a'+suf, scale_art(A['bat_a'], sz), 'enemy', 'bat')
for sz, suf in ((16,'16'),(12,'12'),(8,'8')):
    add_spr16('bat_b'+suf, scale_art(A['bat_b'], sz), 'enemy', 'bat')
for sz, suf in ((16,'16'),(12,'12'),(8,'8')):
    add_spr16('wolf_a'+suf, scale_art(A['wolf_a'], sz), 'enemy', 'wolf')
for sz, suf in ((16,'16'),(12,'12'),(8,'8')):
    add_spr16('wolf_b'+suf, scale_art(A['wolf_b'], sz), 'enemy', 'wolf')
add_spr16('medkit', A['medkit'], 'med', 'med')
add_spr16('flash', A['flash'], 'fx', 'flash')
BAR_ON = SPR_BASE; SPR_BASE += 1
BAR_OFF = SPR_BASE; SPR_BASE += 1
for y in range(8):
    for x in range(8):
        chr_tiles[BAR_ON][y*8+x] = 3 if y < 2 else 2
        chr_tiles[BAR_OFF][y*8+x] = 1
assert SPR_BASE <= 256

with open(os.path.join(OUT,'chr.bin'),'wb') as f:
    for t in chr_tiles:
        f.write(bytes(t))

# ---------------------------------------------------------------- raycaster
TANF = 0.66
DV = np.array([(0,-1),(1,0),(0,1),(-1,0)], dtype=np.float64)

def cast_view(cx, cy, d, mapa, block):
    dv = DV[d]
    rv = np.array([-dv[1], dv[0]], dtype=np.float64)
    xs = np.arange(W, dtype=np.float64)
    t = (xs - 128.0)/128.0 * TANF
    rdx = dv[0] + rv[0]*t
    rdy = dv[1] + rv[1]*t
    rl = np.sqrt(rdx*rdx + rdy*rdy)
    rdx /= rl; rdy /= rl
    ddx = np.where(rdx != 0, 1.0/np.where(rdx==0,1,rdx), 1e9)
    ddy = np.where(rdy != 0, 1.0/np.where(rdy==0,1,rdy), 1e9)
    adx = np.abs(ddx); ady = np.abs(ddy)
    mapx = np.full(W, int(math.floor(cx)), dtype=np.int32)
    mapy = np.full(W, int(math.floor(cy)), dtype=np.int32)
    stepx = np.where(rdx < 0, -1, 1)
    stepy = np.where(rdy < 0, -1, 1)
    sdx = np.where(rdx < 0, (cx - mapx)*adx, (mapx + 1 - cx)*adx)
    sdy = np.where(rdy < 0, (cy - mapy)*ady, (mapy + 1 - cy)*ady)
    # DDA
    side = np.zeros(W, dtype=np.int32)
    hitx = np.zeros(W, dtype=np.int32)
    hity = np.zeros(W, dtype=np.int32)
    wd = np.full(W, 9.0)
    hitc = np.zeros(W, dtype=np.uint8)  # 0 none, 1 wall
    for _ in range(40):
        sx = sdx < sdy
        # step x
        sdx[sx] += adx[sx]
        mapx[sx] += stepx[sx]
        side[sx] = 0
        # step y
        sy = ~sx
        sdy[sy] += ady[sy]
        mapy[sy] += stepy[sy]
        side[sy] = 1
        # check hit
        okx = (mapx >= 0) & (mapx < MW) & (mapy >= 0) & (mapy < MH)
        cxv = np.where(okx, mapx, 0); cyv = np.where(okx, mapy, 0)
        b = block[cyv, cxv] & okx
        newhit = b & (hitc == 0)
        hitc[newhit] = 1
        hitx[newhit] = mapx[newhit]; hity[newhit] = mapy[newhit]
        wd[newhit] = np.where(side[newhit] == 0, sdx[newhit]-adx[newhit],
                             sdy[newhit]-ady[newhit])
        if hitc.all(): break
    mat = np.zeros((H, W), dtype=np.uint8)
    lev = np.zeros((H, W), dtype=np.uint8)
    # floor & ceiling first
    ys = np.arange(H, dtype=np.float64)
    dy = ys - 120.0
    ady = np.abs(dy); ady[ady == 0] = 1e-9
    fd = np.minimum(96.0 / ady, 40.0)
    wx = cx + np.outer(fd, rdx)
    wy = cy + np.outer(fd, rdy)
    cellx = np.floor(wx).astype(np.int32)
    celly = np.floor(wy).astype(np.int32)
    okc = (cellx >= 0) & (cellx < MW) & (celly >= 0) & (celly < MH)
    ccx = np.where(okc, cellx, 0); ccy = np.where(okc, celly, 0)
    cm = mapa[ccy, ccx]
    isceil = (dy < 0)[:, None]
    # ceiling: CEIL mat, level by distance
    fdl = np.clip((fd*0.4).astype(np.int32), 0, 1)
    ceil_lev = np.clip(1 - fdl, 0, 1)
    # floor
    fdfl = np.clip((fd*0.35).astype(np.int32), 0, 2)
    floor_lev = np.clip(2 - fdfl, 0, 2)
    mat = np.where(isceil, CEIL, np.where(cm == PIT, PIT,
              np.where(cm == SWITCH, FLOOR, FLOOR)))
    lev = np.where(isceil, ceil_lev[:, None], np.where(cm == PIT, 0, floor_lev[:, None]))
    # switch pad: central region -> SWITCH mat
    sw = (cm == SWITCH)
    fwx = wx - np.floor(wx); fwy = wy - np.floor(wy)
    pad = sw & (fwx > 0.25) & (fwx < 0.75) & (fwy > 0.25) & (fwy < 0.75)
    mat = np.where(pad, SWITCH, mat)
    lev = np.where(pad, np.clip(floor_lev + 1, 0, 3)[:, None], lev)
    # walls
    for x in range(W):
        if hitc[x] == 0: continue
        hx, hy = hitx[x], hity[x]
        w = max(0.05, wd[x])
        hgt = int(192.0 / w)
        top = 120 - hgt//2
        bot = 120 + hgt//2
        c = mapa[hy, hx]
        if c == DOOR: m = DOOR
        elif c == GATE: m = GATE
        else: m = mapa[hy, hx]
        if side[x] == 0:
            u = cy + wd[x]*rdy[x]
        else:
            u = cx + wd[x]*rdx[x]
        u -= math.floor(u)
        lv = 3 - min(3, int(w*0.55))
        if side[x] == 1: lv = max(0, lv-1)
        y0, y1 = max(0, top), min(H, bot)
        if y1 <= y0: continue
        yy = np.arange(y0, y1)
        v = (yy - top)/max(1, hgt)
        mm = np.full(y1-y0, m, dtype=np.uint8)
        ll = np.full(y1-y0, lv, dtype=np.uint8)
        if m == DOOR:
            edge = (u < 0.08) or (u > 0.92)
            band = np.abs(v - 0.5) < 0.06
            ll = np.where(edge | band, 0, np.minimum(3, lv+1))
        elif m == GATE:
            ll = np.where((int(u*6) % 2) == 0, np.maximum(0, lv-1), lv)
        mat[y0:y1, x] = mm
        lev[y0:y1, x] = ll
    # HUD region
    mat[0:8, 0:64] = HUD
    lev[0:8, 0:64] = 0
    return mat, lev

# ---------------------------------------------------------------- view build
def img_to_view(mat, lev):
    # per-tile material from top-left pixel
    tm = mat[0::8, 0::8]   # 30 x 32
    tl = lev[0::8, 0::8]
    tiles = bytearray(32*30)
    for ty in range(30):
        for tx in range(32):
            m = int(tm[ty, tx]); l = int(tl[ty, tx])
            if isinstance(MAT_TILES[m], list):
                ti = MAT_TILES[m][l]
            else:
                ti = MAT_TILES[m]
            tiles[ty*32+tx] = ti
    # attributes: majority palette per 2x2-tile (16x16 px) block
    pal = MAT_PAL[mat]
    attrs = bytearray(15*16)
    pb = pal.reshape(15, 16, 16, 16)
    for by in range(15):
        for bx in range(16):
            blk = pb[by, :, bx, :]
            cnts = [int((blk == p).sum()) for p in range(4)]
            attrs[by*16+bx] = int(np.argmax(cnts))
    return bytes(tiles), bytes(attrs)

def rle(data):
    out = bytearray()
    i = 0; n = len(data)
    while i < n:
        j = i
        while j < n and data[j] == data[i] and j - i < 255:
            j += 1
        out.append(j - i); out.append(data[i])
        i = j
    return bytes(out)

# ---------------------------------------------------------------- screens
def render_text(img, text, x, y, mat=TEXT, scale=1):
    font = ImageFont.load_default(size=16*scale)
    tmp = Image.new('1', (600, 60), 0)
    d = ImageDraw.Draw(tmp)
    d.text((0,0), text, fill=1, font=font)
    bb = tmp.getbbox()
    if not bb: return
    px = tmp.load()
    for yy in range(bb[1], bb[3]):
        for xx in range(bb[0], bb[2]):
            if px[xx, yy]:
                for sy in range(scale):
                    for sx in range(scale):
                        gx, gy = x + (xx-bb[0])*scale + sx, y + (yy-bb[1])*scale + sy
                        if 0 <= gx < W and 0 <= gy < H:
                            img[0][gy][gx] = mat
                            img[1][gy][gx] = 3

def screen_gradient():
    mat = np.zeros((H, W), dtype=np.uint8)
    lev = np.zeros((H, W), dtype=np.uint8)
    mat[:] = CEIL
    lev[:] = 0
    lev[80:180] = 1
    return mat, lev

def screen_title():
    mat, lev = screen_gradient()
    for x in range(W):
        mh = int(40 + 30*math.sin(x*0.05) + 15*math.sin(x*0.13+2))
        for y in range(max(0,100-mh), 100):
            mat[y, x] = ICE
            lev[y, x] = 1 if (x+y) % 3 else 0
        for y in range(100, 140):
            mat[y, x] = ICE; lev[y, x] = 0
    m, l = np.array(mat), np.array(lev)
    render_text((m, l), "FROSTBOUND", 48, 30, scale=2)
    render_text((m, l), "VAULT OF THE WHITE PEAKS", 24, 64)
    render_text((m, l), "PRESS START", 80, 180)
    return m, l

def screen_clear():
    mat, lev = screen_gradient()
    m, l = np.array(mat), np.array(lev)
    render_text((m, l), "STAGE CLEAR!", 56, 56, scale=2)
    render_text((m, l), "MIRA ESCAPED THE CAVE", 32, 120)
    render_text((m, l), "PRESS START", 80, 180)
    return m, l

def screen_over():
    mat, lev = screen_gradient()
    m, l = np.array(mat), np.array(lev)
    render_text((m, l), "GAME OVER", 64, 76, scale=2)
    render_text((m, l), "PRESS START", 80, 140)
    return m, l

# ---------------------------------------------------------------- render all
views = []          # list of (tiles, attrs)
view_hash = {}      # (tiles, attrs) -> id
vmap_closed = {}    # (cell, d, s) -> view id
vmap_open = {}

def add_view(mat, lev, tag):
    t, a = img_to_view(mat, lev)
    key = (t, a)
    if key in view_hash:
        return view_hash[key]
    vid = len(views)
    view_hash[key] = vid
    views.append((t, a))
    return vid

for mapa, block, store in ((MAPA, BLOCK, vmap_closed), (MAPO, BLOCKO, vmap_open)):
    for y in range(MH):
        for x in range(MW):
            if mapa[y, x] in (ICE, ROCK, GATE, DOOR): continue
            for d in range(4):
                cx, cy = x + 0.5, y + 0.5
                mat, lev = cast_view(cx, cy, d, mapa, block)
                vid = add_view(mat, lev, "c%d_%d_%d" % (x,y,d))
                store[(x,y,d)] = vid

add_view(*screen_title(), tag="title")
add_view(*screen_clear(), tag="clear")
add_view(*screen_over(), tag="over")

# ---------------------------------------------------------------- emit
def hybrid_rle(data):
    out = bytearray()
    i = 0; n = len(data)
    while i < n:
        j = i
        while j < n and data[j] == data[i] and j-i < 127:
            j += 1
        runlen = j - i
        if runlen >= 3:
            out.append(0x80 | (runlen-1)); out.append(data[i])
            i = j
        else:
            k = i
            while k < n:
                m = k
                while m < n and data[m] == data[k] and m-k < 127: m += 1
                if m-k >= 3: break
                k = m
            lit = data[i:k]
            pos = 0
            while pos < len(lit):
                chunk = lit[pos:pos+128]
                out.append(len(chunk)-1)
                out += chunk
                pos += 128
            i = k
    return bytes(out)

blob = bytearray()
offs = []
for t, a in views:
    offs.append(len(blob))
    blob += hybrid_rle(t)
    blob += hybrid_rle(a)
offs.append(len(blob))

with open(os.path.join(OUT,'views.inc'),'w') as f:
    f.write("/* generated by render.py */\n")
    f.write("#define NVIEWS %d\n" % len(views))
    f.write("extern const unsigned char view_data[];\n")
    f.write("extern const unsigned int view_off[];\n")
    f.write("const unsigned char view_data[] = {\n")
    for i in range(0, len(blob), 24):
        f.write(",".join(str(b) for b in blob[i:i+24]) + ",\n")
    f.write("};\n")
    f.write("const unsigned int view_off[] = {%s};\n" % ",".join(str(o) for o in offs))

# view lookup tables: [cell*4+d]  (cell = y*16+x)
def emit_map(f, name, store):
    f.write("const unsigned char %s[16*12*4] = {" % name)
    for y in range(12):
        for x in range(16):
            for d in range(4):
                f.write("%d," % store.get((x,y,d), 0))
    f.write("};\n")

with open(os.path.join(OUT,'vmaps.inc'),'w') as f:
    f.write("/* generated */\n")
    emit_map(f, "vmap_closed", vmap_closed)
    emit_map(f, "vmap_open", vmap_open)

with open(os.path.join(OUT,'views.h'),'w') as f:
    f.write("/* generated */\n")
    f.write("#define V_TITLE %d\n" % (len(views)-3))
    f.write("#define V_CLEAR %d\n" % (len(views)-2))
    f.write("#define V_OVER %d\n" % (len(views)-1))
    f.write("extern const unsigned char vmap_closed[768];\n")
    f.write("extern const unsigned char vmap_open[768];\n")
    f.write("#define spr_hero_stand %d\n" % SPR['hero_stand'])
    f.write("#define spr_hero_walk1 %d\n" % SPR['hero_walk1'])
    f.write("#define spr_hero_walk2 %d\n" % SPR['hero_walk2'])
    f.write("#define spr_hero_jump %d\n" % SPR['hero_jump'])
    f.write("#define spr_hero_shoot %d\n" % SPR['hero_shoot'])
    f.write("#define spr_bat_a16 %d\n" % SPR['bat_a16'])
    f.write("#define spr_bat_b16 %d\n" % SPR['bat_b16'])
    f.write("#define spr_wolf_a16 %d\n" % SPR['wolf_a16'])
    f.write("#define spr_wolf_b16 %d\n" % SPR['wolf_b16'])
    f.write("#define spr_medkit %d\n" % SPR['medkit'])
    f.write("#define spr_flash %d\n" % SPR['flash'])
    f.write("#define bar_on %d\n" % BAR_ON)
    f.write("#define bar_off %d\n" % BAR_OFF)

print("unique views:", len(views), "blob bytes:", len(blob))
print("closed views used:", len(set(vmap_closed.values())), "open:", len(set(vmap_open.values())))