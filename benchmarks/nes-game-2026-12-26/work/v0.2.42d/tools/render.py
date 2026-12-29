#!/usr/bin/env python3
"""Render pre-rendered 3D views (vectorized DDA raycaster with floor/ceiling).
Outputs chr.bin (tile library), views.bin (nametables+attrs), views.asm (labels).
"""
import numpy as np
from PIL import Image
import hashlib

# 4 bg palettes (NES color indices)
PAL = [
    [0x0F, 0x00, 0x10, 0x30],  # 0 rock/snow gray (view)
    [0x0F, 0x11, 0x21, 0x30],  # 1 ice/blue
    [0x0F, 0x06, 0x26, 0x30],  # 2 red/health
    [0x0F, 0x27, 0x26, 0x30],  # 3 gold/special
]

MAPROWS = [
 "############",
 "#P...#..E.#",
 "#.##.#.##.#",
 "#.#....#..#",
 "#.#.##.##.#",
 "#..M.#B..S#",
 "##.##.##..#",
 "#..^.W.G..#",
 "############",
]
H = len(MAPROWS); W = len(MAPROWS[0])
# cell values: 0 wall,1 floor,2 pit,3 medkit,4 bat,5 wolf,6 switch,7 gate,8 exit,9 start
CELLMAP = {'#':0,'.':1,'^':2,'M':3,'B':4,'W':5,'S':6,'G':7,'E':8,'P':9}
cells = np.zeros((H,W), np.int32)
for y,row in enumerate(MAPROWS):
    for x,c in enumerate(row):
        cells[y,x] = CELLMAP[c]
def walkable(x,y):
    if 0<=x<W and 0<=y<H: return cells[y,x] in (1,3,4,5,6,8,9)
    return False

DX=[0,1,0,-1]; DY=[-1,0,1,0]  # N E S W

def render_view(cx, cy, d):
    camx, camy = cx+0.5, cy+0.5
    fx, fy = DX[d], DY[d]
    rx, ry = -fy, fx
    focal = 128.0
    px = np.arange(256); py = np.arange(240)
    PX, PY = np.meshgrid(px, py)          # (240,256)
    sx = (PX-128)/focal
    sy = (120-PY)/focal
    dx = fx + rx*sx
    dy = fy + ry*sx
    dz = sy
    # DDA in 2D
    mapx = np.full((240,256), cx, np.int32)
    mapy = np.full((240,256), cy, np.int32)
    stepx = np.where(dx>0,1,-1); stepy = np.where(dy>0,1,-1)
    adx = np.abs(dx)+1e-9; ady = np.abs(dy)+1e-9
    ddx = 1.0/adx; ddy = 1.0/ady
    sdx = np.where(dx>0, mapx+1-camx, camx-mapx)*ddx
    sdy = np.where(dy>0, mapy+1-camy, camy-mapy)*ddy
    side = np.zeros((240,256), np.int32)
    hit = np.zeros((240,256), bool)
    for _ in range(48):
        step_x = sdx < sdy
        mapx = np.where(step_x, mapx+stepx, mapx)
        sdx = np.where(step_x, sdx+ddx, sdx)
        mapy = np.where(~step_x, mapy+stepy, mapy)
        sdy = np.where(~step_x, sdy+ddy, sdy)
        side = np.where(step_x, 0, 1)
        # clamp for indexing
        mx = np.clip(mapx,0,W-1); my = np.clip(mapy,0,H-1)
        blocked = (cells[my,mx]==0) | (cells[my,mx]==7)
        hit |= (blocked & ~hit)
        if hit.all(): break
    # wall distance
    t_wall = np.where(side==0,
                      (mapx + 0.5*(1-stepx) - camx)/ (dx+1e-9),
                      (mapy + 0.5*(1-stepy) - camy)/ (dy+1e-9))
    t_wall = np.maximum(t_wall, 0.05)
    # floor/ceiling
    t_floor = np.where(dz<0, 0.5/(-dz+1e-9), 1e9)
    t_ceil  = np.where(dz>0, 0.5/(dz+1e-9), 1e9)
    t_floor = np.minimum(t_floor, t_wall)
    t_ceil  = np.minimum(t_ceil, t_wall)
    is_floor = t_floor <= t_ceil
    is_ceil = ~is_floor
    # but only floor/ceiling if closer than wall
    t_min = np.minimum(np.minimum(t_floor,t_ceil), t_wall)
    is_floor = (t_floor == t_min) & (t_floor < 1e8)
    is_ceil = (t_ceil == t_min) & (t_ceil < 1e8)
    is_wall = (t_wall == t_min)
    # world hit positions
    hx = camx + dx*t_min
    hy = camy + dy*t_min
    # shading
    img = np.zeros((240,256,3), np.uint8)
    shade = np.clip(1.0 - t_min/9.0, 0.0, 1.0)
    # floor: snow (bright), texture by world pos
    ftex = ((hx*3).astype(np.int32) + (hy*3).astype(np.int32)) % 2
    fval = np.where(ftex==0, 200, 170)
    # ceiling: rock dark
    ctex = ((hx*5).astype(np.int32) + (hy*7).astype(np.int32)) % 3
    cval = np.array([40,60,80])[np.clip(ctex,0,2)]
    # wall: rock medium with vertical texture
    wtex = ((mapx*7 + mapy*13).astype(np.int32) + (PX//16)) % 3
    wval = np.array([90,120,150])[np.clip(wtex,0,2)]
    val = np.where(is_floor, fval, np.where(is_ceil, cval, wval))
    v = (val * shade).astype(np.uint8)
    img[:,:,0] = v
    img[:,:,1] = v
    img[:,:,2] = np.minimum(255, v.astype(np.int32)+8).astype(np.uint8)
    return img

# ---- quantize to NES: map each pixel to (palette, color index 0-3) with bayer dither ----
BAYER = np.array([[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]], np.float32)/16.0

def nearest_color(rgb, pal_rgb):
    # pal_rgb: (4,3) float
    d = np.linalg.norm(rgb[:,:,None,:]-pal_rgb[None,None,:,:], axis=3)
    return np.argmin(d, axis=2)

def quantize(img, pal_indices):
    """Block-level quantize to solid tiles 0-3 (2-bit packable).
    Returns (tilemap 30x32 of 0-3, attr 64 bytes)."""
    lum = img.astype(np.float32).mean(axis=2)
    levels = [0.0, 102.0, 173.0, 255.0]
    tm = np.zeros((30,32), np.int32)
    for ty in range(30):
        for tx in range(32):
            blk = lum[ty*8:ty*8+8, tx*8:tx*8+8]
            v = blk.mean()
            tm[ty,tx] = int(np.argmin([abs(v-l) for l in levels]))
    attr = np.zeros(64, np.uint8)
    return tm, attr

# approximate NES RGB for our chosen indices (calibrated with chart)
NES_RGB = {
 0x0F:(0,0,0), 0x00:(102,102,102), 0x10:(173,173,173), 0x30:(255,255,255),
 0x11:(21,95,217), 0x21:(100,176,255), 0x06:(108,6,0), 0x26:(254,129,112),
 0x09:(11,72,0), 0x19:(56,135,0), 0x27:(234,158,34), 0x2A:(92,228,48),
 0x20:(255,255,255), 0x29:(234,158,34),
}

def tile_bytes(ci):
    """16 bytes for an 8x8 tile with all pixels = color index ci (0-3)."""
    lo = 0xFF if ci & 1 else 0x00
    hi = 0xFF if ci & 2 else 0x00
    return bytes([lo]*8 + [hi]*8)

def dither_tile(a, b, phase):
    """checkerboard of color indices a,b. phase=0: a on (x+y)%2==0."""
    lo = bytearray(8); hi = bytearray(8)
    for y in range(8):
        for x in range(8):
            c = a if (x+y+phase)%2==0 else b
            if c & 1: lo[y] |= 1<<(7-x)
            if c & 2: hi[y] |= 1<<(7-x)
    return bytes(lo)+bytes(hi)

if __name__ == "__main__":
    # render all views from walkable cells
    rendered = []
    for y in range(H):
        for x in range(W):
            if walkable(x,y):
                for d in range(4):
                    img = render_view(x,y,d)
                    tm, attr = quantize(img, PAL[0])
                    rendered.append((x,y,d,tm))
    # dedupe views
    view_list = []
    lookup = {}
    for (x,y,d,tm) in rendered:
        found = -1
        for i,v in enumerate(view_list):
            if np.array_equal(v,tm): found=i; break
        if found<0:
            found=len(view_list); view_list.append(tm)
        lookup[(x,y,d)] = found
    print("unique views:", len(view_list), "of", len(rendered))
    # packed views: 2 bits per tile, 4 tiles/byte (bits7-6 first). 240 bytes/view.
    vd = bytearray()
    for tm in view_list:
        for ty in range(30):
            for c in range(8):        # 8 bytes per row, 4 tiles each
                b = 0
                for k in range(4):
                    tx = c*4 + k
                    b = (b << 2) | int(tm[ty,tx])
                vd.append(b)
        vd.extend(bytes(16))          # pad to 256 bytes/view
    open("views.bin","wb").write(bytes(vd))
    print("views.bin bytes:", len(vd), "per view:", len(vd)//len(view_list))
    # cells grid
    open("cells.bin","wb").write(cells.astype(np.uint8).reshape(-1).tobytes())
    # lookup: (y*W+x)*4+d -> 2-byte view index
    lt = bytearray()
    for y in range(H):
        for x in range(W):
            for d in range(4):
                vi = lookup.get((x,y,d),0)
                lt.append(vi&0xFF); lt.append((vi>>8)&0xFF)
    open("lookup.bin","wb").write(bytes(lt))
    print("lookup entries:", len(lt), "W H:", W, H)
    Image.fromarray(render_view(1,1,0)).save("test_view.png")