#!/usr/bin/env python3
"""Render all pre-baked views, pack RLE, emit C data + chr.bin + previews."""
import sys
from rb_data import (MAP, WID, HEI, SPAWNS, MEDKITS, SWITCH, GATE, START,
                     START_DIR, cell, PAL, TILES, TORDER, FONT, FONT_ORDER,
                     glyph, art)
from rb_sprites import SPR

F = 16.0          # focal length in tiles
EYE = 0.55        # camera height
CEIL = 1.25       # ceiling height
MAXD = 14.0
HY = 14.0         # horizon row (tile units)
DIRV = [(0, -1), (1, 0), (0, 1), (-1, 0)]

def render_view(gx, gy, dirn, gate_open):
    fdx, fdy = DIRV[dirn]
    rdx, rdy = -fdy, fdx
    cx, cy = gx + 0.5, gy + 0.5
    tiles = []
    saw_gate = False
    for ty in range(4, 30):
        row = []
        for tx in range(32):
            X = (tx + 0.5 - 16) / F
            vy = (HY - (ty + 0.5)) / F
            dx = fdx + rdx * X
            dy = fdy + rdy * X
            # DDA
            mx, my = int(cx), int(cy)
            sdx = 1.0 / dx if dx else 1e9
            sdy = 1.0 / dy if dy else 1e9
            sx = (mx + 1 - cx) * sdx if dx > 0 else (mx - cx) * sdx
            sy = (my + 1 - cy) * sdy if dy > 0 else (my - cy) * sdy
            tx_d = 1e9
            hit = False
            side = 0
            for _ in range(40):
                if sx < sy:
                    mx += 1 if dx > 0 else -1
                    t = sx
                    sx += sdx
                    side = 0
                else:
                    my += 1 if dy > 0 else -1
                    t = sy
                    sy += sdy
                    side = 1
                if t > MAXD:
                    break
                c = cell(mx, my)
                solid = c == '#' or (c == 'G' and not gate_open)
                if solid:
                    tx_d = t
                    hit = True
                    if c == 'G' and not gate_open:
                        saw_gate = True
                    break
            tf = EYE / (-vy) if vy < 0 else 1e9
            tc = (CEIL - EYE) / vy if vy > 0 else 1e9
            px, py = cx + dx * min(tx_d, tf, tc), cy + dy * min(tx_d, tf, tc)
            fx, fy = int(px), int(py)
            if tf < tx_d and tf < tc and vy < 0:
                c = cell(fx, fy)
                if c == 'v':
                    row.append(TILES_IDX['pit'])
                elif c == 'S':
                    row.append(TILES_IDX['plate_on'])
                else:
                    band = 0 if tf < 2.5 else 1
                    row.append(TILES_IDX[f'floor{band}{(fx + fy + int(tf)) % 2}'])
            elif tc < tx_d and vy > 0:
                row.append(TILES_IDX[f'ceil{(fx + fy + int(tc)) % 2}'])
            elif hit:
                c = cell(fx, fy)
                if c == 'D':
                    row.append(TILES_IDX['door'])
                elif c == 'G' and not gate_open:
                    row.append(TILES_IDX['gate_c'])
                else:
                    band = 0 if tx_d < 2 else (1 if tx_d < 4.5 else 2)
                    row.append(TILES_IDX[f'wall{band}{(side + fx + fy) % 2}'])
            else:
                row.append(TILES_IDX['void'])
        tiles.append(row)
    # assemble 30 rows: row0+1 blank, rows 2..29 view
    grid = [[0] * 32 for _ in range(4)] + tiles
    attr = [0] * 64
    for ar in range(8):
        for ac in range(8):
            if ar == 0 and ac < 3:
                attr[ar * 8 + ac] = 3
                continue
            has_pit = has_ice = has_door = False
            for r in range(4):
                for c in range(4):
                    t = grid[ar * 4 + r][ac * 4 + c] if ar * 4 + r < 30 else 0
                    n = IDX_NAME[t]
                    if n == 'pit':
                        has_pit = True
                    elif n == 'door':
                        has_door = True
                    elif n.startswith('ceil'):
                        has_ice = True
            p = 2 if has_pit else (3 if has_door else (1 if has_ice else 0))
            attr[ar * 8 + ac] = p
    return grid, attr, saw_gate

# ---- tile index registry (must match emit order)
TILES_IDX = {n: i for i, n in enumerate(TORDER)}
IDX_NAME = {i: n for n, i in TILES_IDX.items()}

def rle(vals):
    out = []
    run = 1
    for i in range(1, len(vals)):
        if vals[i] == vals[i - 1] and run < 255:
            run += 1
        else:
            out.append((run, vals[i - 1]))
            run = 1
    out.append((run, vals[-1]))
    return out

def emit_views(views, sel):
    offs, blobs = [], []
    pos = 0
    for nm, grid, attr in views:
        flat = [t for row in grid for t in row] + attr
        b = []
        for ln, v in rle(flat):
            b.append(ln)
            b.append(v)
        blobs.append(bytes(b))
        offs.append(pos)
        pos += len(b)
    allb = b''.join(blobs)
    with open('views.c', 'w') as f:
        f.write('#include "game.h"\n')
        f.write(f'const unsigned char VDATA[{pos}] = {{\n')
        for i in range(0, pos, 32):
            f.write(','.join(str(x) for x in allb[i:i + 32]) + ',\n')
        f.write('};\n')
        f.write(f'const unsigned int VOFF[{len(views)}] = {{\n')
        f.write(','.join(str(o) for o in offs) + '};\n')
        f.write(f'#define NVIEWS {len(views)}\n')
        f.write(f'const unsigned int VSEL[{len(sel)}][2] = {{\n')
        for a, b in sel:
            f.write(f'{a},{b},\n')
        f.write('};\n')
    return pos

def main():
    views = []
    sel = []
    for gy in range(HEI):
        for gx in range(WID):
            c = cell(gx, gy)
            if c == '#':
                continue
            for d in range(4):
                grid, attr, sg = render_view(gx, gy, d, False)
                cid = len(views)
                views.append((f"{gx},{gy},{d}", grid, attr))
                if sg:
                    grid2, attr2, _ = render_view(gx, gy, d, True)
                    views.append((f"{gx},{gy},{d},open", grid2, attr2))
                    oid = len(views)
                else:
                    oid = cid
                sel.append((cid, oid))
    # ---- chr: bg tiles, font, sprites
    chr_tiles = [bytearray(16) for _ in range(256)]
    def put(idx, vals):
        for i in range(8):
            for j in range(8):
                chr_tiles[idx][i * 2] |= (vals[i * 8 + j] & 1) << j
                chr_tiles[idx][i * 2 + 1] |= ((vals[i * 8 + j] >> 1) & 1) << j
    for i, n in enumerate(TORDER):
        put(i, TILES[n])
    FONTBASE = len(TORDER)
    for i, ch in enumerate(FONT_ORDER):
        put(FONTBASE + i, glyph(ch))
    SPRBASE = (FONTBASE + len(FONT_ORDER) + 1) & ~1
    spr_ids = {}
    i = SPRBASE
    order16 = ["hero_stand", "hero_walka", "hero_walkb", "hero_jump", "hero_shoot",
               "bat_near", "bat_near2", "wolf_near", "wolf_near2"]
    order8 = ["bat_far", "bat_far2", "wolf_far", "wolf_far2", "medkit", "flash"]
    for n in order16:
        spr_ids[n] = i
        put(i, SPR[n])
        put(i + 1, SPR[n][64:])
        i += 2
    for n in order8:
        spr_ids[n] = i
        put(i, SPR[n])
        i += 1
    with open('chr.bin', 'wb') as f:
        for t in chr_tiles:
            f.write(bytes(t))
    n = emit_views(views, sel)
    print(f"views={len(views)} bytes={n} open cells={sum(1 for r in MAP for c in r if c != '#')}")
    # ---- previews
    from PIL import Image
    for nm, grid, attr in views[:6]:
        img = Image.new('RGB', (256, 240))
        px = img.load()
        for ty in range(30):
            for tx in range(32):
                t = grid[ty][tx]
                a = attr[(ty // 4) * 8 + tx // 4]
                pal = PAL[a]
                for yy in range(8):
                    for xx in range(8):
                        v = TILES[IDX_NAME[t]][yy * 8 + xx] if t < len(TORDER) else 0
                        px[tx * 8 + xx, ty * 8 + yy] = RGB[v] if v else (0, 0, 0)
        img.resize((512, 480), Image.NEAREST).save(f'prev_{nm.replace(",", "_")}.png')

RGB = [(0, 0, 0), (124, 124, 124), (0, 0, 252), (68, 40, 124), (132, 4, 124),
       (188, 4, 84), (248, 24, 20), (248, 80, 80), (248, 120, 24), (248, 176, 24),
       (232, 248, 24), (200, 248, 180), (124, 248, 188), (24, 224, 248), (104, 132, 248),
       (84, 84, 248), (0, 0, 0), (0, 124, 0), (0, 188, 28), (0, 124, 124), (0, 84, 248),
       (0, 40, 248), (132, 4, 248), (248, 40, 248), (248, 0, 248), (248, 120, 248),
       (248, 176, 248), (248, 248, 248), (248, 216, 168), (248, 224, 192), (248, 248, 216),
       (248, 248, 248)]

if __name__ == '__main__':
    main()