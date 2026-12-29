#!/usr/bin/env python3
# Generates CHR (tiles+sprites), PRG (code+data tables), and game.nes for the
# snowy-cave 3D game. BX3D-style: precomputed per-view column descriptors.
import numpy as np
from PIL import Image

# ---------------- palette ----------------
# P0: [bg, light, mid, dark]  (cool snow/ice scheme)
BG   = 0x0F   # universal background (will verify)
C1   = 0x21   # snow highlight (pale)
C2   = 0x12   # stone mid (blue)
C3   = 0x01   # shadow (dark)
P0 = [BG, C1, C2, C3]

# ---------------- geometry ----------------
HORIZON = 124
KV = 208.0
EYE = 0.5
W = 256
H = 240
NTW, NTH = 32, 30          # nametable tiles
FOV_TAN = 0.70             # tan(35deg)

def rowdist():
    # horizontal distance to floor for each tile row center
    t = []
    for r in range(NTH):
        y = r*8 + 4
        d = EYE*KV/(y - HORIZON) if y > HORIZON else 99.0
        t.append(d)
    return t
ROWD = rowdist()

def walltop(d):
    if d <= 0: return 0
    half = 0.5*KV/d
    return max(0, int((HORIZON - half)//8))
def wallbot(d):
    if d <= 0: return NTH-1
    half = 0.5*KV/d
    return min(NTH-1, int((HORIZON + half)//8))
WTOP = [walltop(d) for d in range(16)]
WBOT = [wallbot(d) for d in range(16)]

# quantize distance to 1..15 for descriptor
def qd(d):
    d = max(1, min(15, int(round(d))))
    return d

# ---------------- map ----------------
# chars: # rock  % snowrock  = ice  G gate  D door  S switch
#        . floor  , pit  p start  w wolf  b bat  m medkit  x exit
MAP = [
"##############",
"#p.m.#....b..#",
"#...#..b.....#",
"#............#",
"#.###..b.....#",
"#.############",
"#,############",
"#.############",
"#.############",
"#....w.......#",
"#..m......S..#",
"#.....w......#",
"######G#######",
"#.....x......#",
"##############",
]
MW = max(len(r) for r in MAP)
MAP = [r.ljust(MW,'#') for r in MAP]
MH = len(MAP)
for i,r in enumerate(MAP):
    assert len(r)==MW, (i,len(r),r)

CELL = {}   # (x,y)->char
for y in range(MH):
    for x in range(MW):
        CELL[(x,y)] = MAP[y][x]

WALK = set('.')
PIT  = set(',')
def is_wall(ch): return ch in '#%==GSD'
def solid(x,y,gate_open):
    if x<0 or y<0 or x>=MW or y>=MH: return True
    ch = CELL.get((x,y),'#')
    if ch=='G': return not gate_open
    return is_wall(ch)
def is_pit(x,y): return CELL.get((x,y),'.')==','

# entities
ENT = []   # (type,x,y)
START = None
for y in range(MH):
    for x in range(MW):
        ch = CELL[(x,y)]
        if ch=='p': START=(x,y)
        elif ch in 'wbm': ENT.append((ch,x,y))
EXIT = None
for y in range(MH):
    for x in range(MW):
        if CELL[(x,y)]=='x': EXIT=(x,y)
SWITCH=None
for y in range(MH):
    for x in range(MW):
        if CELL[(x,y)]=='S': SWITCH=(x,y)
GATE=None
for y in range(MH):
    for x in range(MW):
        if CELL[(x,y)]=='G': GATE=(x,y)

# walkable cells list
WALKCELLS = []
for y in range(MH):
    for x in range(MW):
        if CELL[(x,y)] in '.pbmx':
            WALKCELLS.append((x,y))
CELLIDX = {c:i for i,c in enumerate(WALKCELLS)}
NVIEWS = len(WALKCELLS)*4

# ---------------- raycast ----------------
DIRS = [(0,-1),(1,0),(0,1),(-1,0)]  # N,E,S,W  (y down)
MAT = {'#':0,'%':1,'=':2,'G':3,'D':4,'S':5}
def raycast(cx,cy,dr,gate_open):
    fx,fy = DIRS[dr]
    rx,ry = -fy, fx          # camera right
    camx0 = cx+0.5; camy0 = cy+0.5
    wallb = bytearray(32)
    pitm = bytearray(64)
    for col in range(32):
        sx = col*8+4
        camx = (sx/128.0 - 1.0)*FOV_TAN
        rdx = fx + rx*camx
        rdy = fy + ry*camx
        if rdx==0: rdx=1e-9
        if rdy==0: rdy=1e-9
        mapx, mapy = int(camx0), int(camy0)
        stepx = 1 if rdx>0 else -1
        stepy = 1 if rdy>0 else -1
        deltx = abs(1.0/rdx); delty = abs(1.0/rdy)
        side_x = ((mapx+1.0-camx0) if rdx>0 else (camx0-mapx))*deltx
        side_y = ((mapy+1.0-camy0) if rdy>0 else (camy0-mapy))*delty
        hit=False
        t_hit=0
        for _ in range(80):
            if side_x < side_y:
                side_x += deltx; mapx += stepx; t_hit = side_x
            else:
                side_y += delty; mapy += stepy; t_hit = side_y
            ch = CELL.get((mapx,mapy),'#')
            if ch=='G' and gate_open: continue
            if is_wall(ch):
                hit=True; break
        if hit:
            d = qd(t_hit)
            mat = MAT.get(CELL.get((mapx,mapy),'#'),0)
            wallb[col] = (d & 0x0F) | ((mat & 0x07)<<4)
        else:
            wallb[col] = 15
        bits = 0
        for rr in range(NTH):
            y = rr*8+4
            if y <= HORIZON: continue
            t = EYE*KV/(y-HORIZON)
            fpx = camx0 + rdx*t
            fpy = camy0 + rdy*t
            if is_pit(int(fpx),int(fpy)):
                bit = rr - (HORIZON//8)
                if 0 <= bit < 16:
                    bits |= (1<<bit)
        pitm[col*2] = bits & 0xFF
        pitm[col*2+1] = (bits>>8)&0xFF
    return bytes(wallb), bytes(pitm)

# build all views
VIEWS = {}
for ci,(cx,cy) in enumerate(WALKCELLS):
    for dr in range(4):
        VIEWS[(ci,dr)] = raycast(cx,cy,dr,False)
GATEALT = {}
for ci,(cx,cy) in enumerate(WALKCELLS):
    for dr in range(4):
        a = raycast(cx,cy,dr,True)
        if a!=VIEWS[(ci,dr)]:
            GATEALT[(ci,dr)] = a

# ---------------- map validation (BFS) ----------------
def reachable(gate_open):
    seen=set([START]); q=[START]
    while q:
        x,y=q.pop()
        for dx,dy in DIRS:
            nx,ny=x+dx,y+dy
            if (nx,ny) in seen: continue
            if solid(nx,ny,gate_open): continue
            seen.add((nx,ny)); q.append((nx,ny))
    return seen
r_closed = reachable(False)
r_open = reachable(True)
print("reachable closed:",len(r_closed),"open:",len(r_open))
print("exit reachable closed:",EXIT in r_closed,"open:",EXIT in r_open)
print("start:",START,"exit:",EXIT,"switch:",SWITCH,"gate:",GATE)
print("views:",len(VIEWS),"gatealt:",len(GATEALT),"walkcells:",len(WALKCELLS))

# =====================================================================
#  OUTPUT: tiles, sprites, font, screens, data tables
# =====================================================================
# palette indices for background tiles:
#   0 = BG (dark), 1 = light, 2 = mid, 3 = dark2
BGc = 0x02
Lc  = 0x21   # light (snow)
Mc  = 0x12   # mid (stone)
Dc  = 0x01   # dark
P0 = [BGc, Lc, Mc, Dc]
# sprite palettes
P1 = [0x0F, 0x26, 0x07, 0x21]   # heroine/medkit/bullet: trans, skin, hair, jacket
P2 = [0x0F, 0x07, 0x01, 0x16]   # enemies: trans, fur, dark, eye
P3 = [0x0F, 0x28, 0x18, 0x12]

import os
TILES = []          # list of 8x8 lists of palette indices (0-3)
def add_tile(rows):
    # rows: list of 8 strings of 8 chars '0'..'3'
    t = [[int(c) for c in row] for row in rows]
    TILES.append(t)
    return len(TILES)-1

def bayer(x,y):
    m = [[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]]
    return m[y&3][x&3]/16.0

def dither(a,b,density):
    # returns 8x8 of 0(a)/1(b) with given density of b
    g=[]
    for y in range(8):
        row=[]
        for x in range(8):
            row.append(1 if bayer(x,y)<density else 0)
        g.append(row)
    return g

# --- floor / ceiling / pit ---
FLOOR=[]; CEIL=[]
for s in range(4):
    dens = [0.0,0.35,0.65,1.0][s]
    g = dither(2,0,dens)   # mid vs dark
    rows=[]
    for y in range(8):
        row=''
        for x in range(8):
            base = 2 if g[y][x]==0 else 0
            # sprinkle light speckle on near floors
            if s==0 and (x*8+y*3)%11==0: base=1
            row+=str(base)
        rows.append(row)
    FLOOR.append(add_tile(rows))
for s in range(4):
    dens=[0.2,0.5,0.8,1.0][s]
    g=dither(0,0,dens)
    rows=[]
    for y in range(8):
        row=''
        for x in range(8):
            base = 0 if ((x+y*2)%7)!=0 else (2 if s<2 else 0)
            if s>=2: base=0
            row+=str(base)
        rows.append(row)
    CEIL.append(add_tile(rows))
# pit tile: dark hole with jagged edges
pitrows=[]
for y in range(8):
    row=''
    for x in range(8):
        if y==0: row+='3'
        elif y==7: row+='2'
        else: row+='0' if (x+y)%3 else '3'
    pitrows.append(row)
PIT_T = add_tile(pitrows)

# --- wall materials x 4 shades ---
# material base patterns (0/1) and the two colors used
def mixpat(pat, ca, cb, shade):
    # shade 0..3: blend from bright(ca) to dark(cb) using dither
    bright = [1.0,0.7,0.4,0.15][shade]
    rows=[]
    for y in range(8):
        row=''
        for x in range(8):
            base = ca if pat[y][x]==0 else cb
            # dither toward the other extreme
            if bayer(x,y) > bright and base==ca:
                base = cb
            row+=str(base)
        rows.append(row)
    return rows

# base patterns
rock_pat = [
"00110011",
"01111110",
"11011011",
"11111111",
"01100110",
"11111111",
"11011101",
"01111110",
]
snow_pat = [
"11111111",
"10111101",
"11111111",
"01111110",
"11111111",
"11011111",
"11111101",
"11111111",
]
ice_pat = [
"11011101",
"10111011",
"11111111",
"01111110",
"11111111",
"11011101",
"10111011",
"11111111",
]
gate_pat = [
"11111111",
"10101010",
"11111111",
"10101010",
"11111111",
"10101010",
"11111111",
"11111111",
]
door_pat = [
"11111111",
"10000001",
"10111101",
"10100101",
"10100101",
"10111101",
"10000001",
"11111111",
]
switch_pat = [
"11111111",
"11100111",
"11011011",
"10111101",
"11111111",
"11111111",
"11111111",
"11111111",
]
MATPAT = [rock_pat, snow_pat, ice_pat, gate_pat, door_pat, switch_pat]
MATCOL = [(2,0),(1,2),(1,0),(0,1),(1,2),(2,1)]   # (ca,cb) per material
WALL=[]
WALL_BASE = len(TILES)
for m in range(6):
    ca,cb = MATCOL[m]
    pat = [ [1 if c=='1' else 0 for c in row] for row in MATPAT[m] ]
    for s in range(4):
        rows = mixpat(pat, ca, cb, s)
        # convert to palette indices: ca/cb are indices 0-3
        WALL.append(add_tile(rows))
# WALL[m*4+s]

# --- font 5x7 ---
FONT = {
'A':"01110,10001,10001,11111,10001,10001,10001",
'B':"11110,10001,10001,11110,10001,10001,11110",
'C':"01111,10000,10000,10000,10000,10000,01111",
'D':"11110,10001,10001,10001,10001,10001,11110",
'E':"11111,10000,10000,11110,10000,10000,11111",
'F':"11111,10000,10000,11110,10000,10000,10000",
'G':"01111,10000,10000,10111,10001,10001,01111",
'H':"10001,10001,10001,11111,10001,10001,10001",
'I':"11111,00100,00100,00100,00100,00100,11111",
'J':"00111,00010,00010,00010,00010,10010,01100",
'K':"10001,10010,10100,11000,10100,10010,10001",
'L':"10000,10000,10000,10000,10000,10000,11111",
'M':"10001,11011,10101,10101,10001,10001,10001",
'N':"10001,11001,10101,10011,10001,10001,10001",
'O':"01110,10001,10001,10001,10001,10001,01110",
'P':"11110,10001,10001,11110,10000,10000,10000",
'Q':"01110,10001,10001,10001,10101,10010,01101",
'R':"11110,10001,10001,11110,10100,10010,10001",
'S':"01111,10000,10000,01110,00001,00001,11110",
'T':"11111,00100,00100,00100,00100,00100,00100",
'U':"10001,10001,10001,10001,10001,10001,01110",
'V':"10001,10001,10001,10001,10001,01010,00100",
'W':"10001,10001,10001,10101,10101,11011,10001",
'X':"10001,10001,01010,00100,01010,10001,10001",
'Y':"10001,10001,01010,00100,00100,00100,00100",
'Z':"11111,00001,00010,00100,01000,10000,11111",
'0':"01110,10001,10011,10101,11001,10001,01110",
'1':"00100,01100,00100,00100,00100,00100,01110",
'2':"01110,10001,00001,00010,00100,01000,11111",
'3':"11111,00010,00100,00010,00001,10001,01110",
'4':"00010,00110,01010,10010,11111,00010,00010",
'5':"11111,10000,11110,00001,00001,10001,01110",
'6':"00110,01000,10000,11110,10001,10001,01110",
'7':"11111,00001,00010,00100,01000,01000,01000",
'8':"01110,10001,10001,01110,10001,10001,01110",
'9':"01110,10001,10001,01111,00001,00010,01100",
' ':"00000,00000,00000,00000,00000,00000,00000",
'-':"00000,00000,00000,11111,00000,00000,00000",
'.':"00000,00000,00000,00000,00000,01100,01100",
'!':"00100,00100,00100,00100,00100,00000,00100",
':':"00000,01100,01100,00000,01100,01100,00000",
'/':"00001,00010,00010,00100,01000,01000,10000",
}
FONTTILE={}
for ch,dat in FONT.items():
    rows7 = dat.split(',')
    rows=[]
    for r in rows7:
        row = r + '000'   # pad to 8 (5x7 + margin)
        rows.append(row[:8])
    # fill remaining row to 8
    while len(rows)<8: rows.append('00000000')
    rows = rows[:8]
    t=[]
    for row in rows:
        t.append([1 if c=='1' else 0 for c in row])
    FONTTILE[ch]=add_tile(t)

# HUD tiles: heart/full bar segment, empty bar, hp label handled by font
BAR_FULL = add_tile(["11111111","12222221","12222221","12222221","12222221","12222221","12222221","11111111"])
BAR_EMPTY= add_tile(["11111111","10000001","10000001","10000001","10000001","10000001","10000001","11111111"])
BAR_MID  = add_tile(["11111111","12222221","12222221","12222221","12222221","12222221","12222221","11111111"])

print("tiles so far:",len(TILES))

# --- solid + heart ---
SOLID = add_tile(["00000000","00000000","00000000","00000000","00000000","00000000","00000000","00000000"])
BLANK = add_tile(["00000000","00000000","00000000","00000000","00000000","00000000","00000000","00000000"])
HEART = add_tile(["00000000","01101100","12212210","12222210","12222210","01222100","00122100","00011000"])

# =====================================================================
#  SPRITES (8x16). chars '0'..'3' = sprite palette index (0=transparent)
# =====================================================================
SPRITES = []   # each: base tile id (even), 2 tiles
def add_sprite(rows16):
    assert len(rows16)==16 and all(len(r)==8 for r in rows16)
    top = rows16[:8]; bot = rows16[8:]
    t1 = add_tile(top); t2 = add_tile(bot)
    assert t2 == t1+1
    SPRITES.append(t1)
    return t1

def H(hair=2, jak=3, skin=1, pants=1, boot=2, legs="01101100,01101100,01101100,02202200,02202200", arms="33333333"):
    head = ["00222200","02222220","02222220","00222200"]
    torso= ["03333330", arms, "31333313", "33333333", "03333330"]
    hip  = ["01111110","01111110"]
    legrows = legs.split(',')
    return head+torso+hip+legrows

# pad so sprite bases start on an even tile id (required for 8x16 sprites)
if len(TILES) % 2:
    add_tile(["00000000"]*8)

HERO_STAND = add_sprite(H(legs="01101100,01101100,01101100,02202200,02202200"))
HERO_WA    = add_sprite(H(legs="01100110,01100110,01100110,02200220,02200220"))
HERO_WB    = add_sprite(H(legs="01100110,00110110,00110110,00220220,00220220"))
HERO_JUMP  = add_sprite(H(legs="01111110,01100110,01100110,02200220,00000000"))
HERO_SHOOT = add_sprite(H(arms="33333333", legs="01101100,01101100,01101100,02202200,02202200"))
# shoot: override one arm row to show extended arm
# (we'll just reuse; arm detail minor)

# bat: 3 sizes (small/med/large), 2 wing frames
def bat(size, wing):
    rows = ["00000000"]*16
    if size==0:   # small ~4x4
        cy=6
        rows[cy]   ="00011000"
        rows[cy+1] ="00111100"
        rows[cy+2] ="00011000"
        if wing: rows[cy-1]="01000010"; rows[cy+3]="01000010"
        else: rows[cy-1]="00000000"; rows[cy]=("01011010" if False else rows[cy])
    elif size==1: # med ~6x8
        cy=4
        rows[cy]  ="01000010"
        rows[cy+1]="01100110"
        rows[cy+2]="01111110"
        rows[cy+3]="01111110"
        rows[cy+4]="00111100"
        rows[cy+5]="00011000"
        if wing:
            rows[cy-1]="10000001"
            rows[cy+6]="10000001"
    else:         # large ~8x12
        cy=2
        rows[cy]  ="10000001"
        rows[cy+1]="11000011"
        rows[cy+2]="11100111"
        rows[cy+3]="11111111"
        rows[cy+4]="01111110"
        rows[cy+5]="01111110"
        rows[cy+6]="00111100"
        rows[cy+7]="00111100"
        rows[cy+8]="00011000"
        rows[cy+9]="00011000"
        if wing:
            rows[cy-1]="10000001"
    return rows
BAT=[]
for s in range(3):
    for w in range(2):
        BAT.append(add_sprite(bat(s,w)))

# wolf: 3 sizes, 2 run frames (facing camera)
def wolf(size, frame):
    rows=["00000000"]*16
    if size==0:
        cy=7
        rows[cy]  ="01000010"
        rows[cy+1]="01111110"
        rows[cy+2]="01211210"
        rows[cy+3]="01111110"
        rows[cy+4]="00111100"
        if frame: rows[cy+5]="01100110"
        else: rows[cy+5]="01000010"
    elif size==1:
        cy=5
        rows[cy]  ="01000010"
        rows[cy+1]="01100110"
        rows[cy+2]="01111110"
        rows[cy+3]="01211210"
        rows[cy+4]="01111110"
        rows[cy+5]="01122110"
        rows[cy+6]="00111100"
        rows[cy+7]="00111100"
        if frame: rows[cy+8]="01100110"; rows[cy+9]="01000010"
        else: rows[cy+8]="01000010"; rows[cy+9]="01100110"
    else:
        cy=2
        rows[cy]  ="01000010"
        rows[cy+1]="01100110"
        rows[cy+2]="01111110"
        rows[cy+3]="01111110"
        rows[cy+4]="01211210"
        rows[cy+5]="01211210"
        rows[cy+6]="01111110"
        rows[cy+7]="01122110"
        rows[cy+8]="01122110"
        rows[cy+9]="00111100"
        rows[cy+10]="00111100"
        if frame: rows[cy+11]="01100110"; rows[cy+12]="01000010"
        else: rows[cy+11]="01000010"; rows[cy+12]="01100110"
    return rows
WOLF=[]
for s in range(3):
    for f in range(2):
        WOLF.append(add_sprite(wolf(s,f)))

# medkit: 3 sizes
def med(size):
    rows=["00000000"]*16
    if size==0:
        rows[7]="01111110"; rows[8]="01133110"; rows[9]="01111110"
    elif size==1:
        rows[6]="01111110"; rows[7]="01222210"; rows[8]="01233210"; rows[9]="01222210"; rows[10]="01111110"
    else:
        rows[4]="01111110"; rows[5]="01222210"; rows[6]="01222210"; rows[7]="01233210"; rows[8]="01233210"; rows[9]="01222210"; rows[10]="01222210"; rows[11]="01111110"
    return rows
MED=[]
for s in range(3):
    MED.append(add_sprite(med(s)))

# bullet 8x16 sprite
BULLET = add_sprite(["00000000","00000000","00000000","00000000","00000000","00000000","00011000","00113100","00113100","00011000","00000000","00000000","00000000","00000000","00000000","00000000"])

print("total CHR tiles:",len(TILES))
assert len(TILES)<=512

# =====================================================================
#  SCREENS (30x30 tile maps)
# =====================================================================
def blank_screen():
    return [[SOLID]*32 for _ in range(30)]
def put_text(scr, text, row):
    c0 = (32-len(text))//2
    for i,ch in enumerate(text):
        if 0<=c0+i<32 and ch in FONTTILE:
            scr[row][c0+i] = FONTTILE[ch]
def blank(): return [[SOLID]*32 for _ in range(30)]

TITLE = blank()
put_text(TITLE,"FROSTBITE",7)
put_text(TITLE,"CAVE",9)
put_text(TITLE,"OF THE WHITE PEAK",11)
put_text(TITLE,"PRESS START",16)
put_text(TITLE,"ARROWS WALK AND TURN",19)
put_text(TITLE,"A JUMP   B SHOOT",21)

CLEAR = blank()
put_text(CLEAR,"STAGE CLEAR!",9)
put_text(CLEAR,"YOU ESCAPED",13)
put_text(CLEAR,"THE FROZEN CAVE",15)
put_text(CLEAR,"PRESS START",20)

OVER = blank()
put_text(OVER,"GAME OVER",9)
put_text(OVER,"THE CAVE",13)
put_text(OVER,"CLAIMS YOU",15)
put_text(OVER,"PRESS START",20)

# =====================================================================
#  geometry tables
# =====================================================================
def shade_of(d):
    return 0 if d<3 else (1 if d<5 else (2 if d<9 else 3))
WTOP=[0]*16; WBOT=[0]*16; DSHADE=[0]*16
for d in range(16):
    dd = max(1,d)
    half = int(round(KV*0.5/dd))
    WTOP[d]=max(0,(HORIZON-half)//8)
    WBOT[d]=min(29,(HORIZON+half)//8)
    DSHADE[d]=shade_of(dd)
FLOORSH=[0]*30; CEILSH=[0]*30
for rr in range(30):
    y=rr*8+4
    if y<=HORIZON:
        t = (1.0-EYE)*KV/max(1,(HORIZON-y))
        CEILSH[rr]=shade_of(int(t)+1)
        FLOORSH[rr]=0
    else:
        t = EYE*KV/(y-HORIZON)
        FLOORSH[rr]=shade_of(int(t)+1)
        CEILSH[rr]=0

# =====================================================================
#  emit CHR
# =====================================================================
def tile_bytes(t):
    out=bytearray()
    for y in range(8):
        for half in range(2):
            b=0
            for i in range(4):
                x = half*4 + i
                b |= (t[y][x] & 3) << (6-2*i)
            out.append(b)
    return bytes(out)
chr_data = bytearray()
for t in TILES:
    chr_data += tile_bytes(t)
while len(chr_data) < 8192:
    chr_data += b'\x00'*16
open('chr.bin','wb').write(bytes(chr_data))

# =====================================================================
#  emit data.s
# =====================================================================
def emit_bytes(f, label, data):
    f.write(label + ":\n")
    for i in range(0,len(data),16):
        f.write("  .byte " + ",".join(str(b) for b in data[i:i+16]) + "\n")

with open('data.s','w') as f:
    f.write("; auto-generated by gen.py\n")
    f.write(".segment \"DATA\"\n\n")
    # equates for tile ids
    f.write(f"FLOOR0 .equ {FLOOR[0]}\nFLOOR1 .equ {FLOOR[1]}\nFLOOR2 .equ {FLOOR[2]}\nFLOOR3 .equ {FLOOR[3]}\n")
    f.write(f"CEIL0 .equ {CEIL[0]}\nCEIL1 .equ {CEIL[1]}\nCEIL2 .equ {CEIL[2]}\nCEIL3 .equ {CEIL[3]}\n")
    f.write(f"PIT_T .equ {PIT_T}\nSOLID .equ {SOLID}\nBLANK .equ {BLANK}\nHEART .equ {HEART}\n")
    f.write(f"BAR_FULL .equ {BAR_FULL}\nBAR_EMPTY .equ {BAR_EMPTY}\n")
    f.write(f"WALL0 .equ {WALL_BASE}\n")
    f.write(f"HERO .equ {HERO_STAND}\nBATB .equ {BAT[0]}\nWOLFB .equ {WOLF[0]}\nMEDB .equ {MED[0]}\nBULLETB .equ {BULLET}\n")
    f.write(f"HORIZON .equ {HORIZON}\nMW .equ {MW}\nMH .equ {MH}\n")
    f.write(f"NCELLS .equ {len(WALKCELLS)}\nNVIEWS .equ {len(WALKCELLS)*4}\n")
    # geometry
    emit_bytes(f,"WTAB",bytes(WTOP))
    emit_bytes(f,"WBOTTAB",bytes(WBOT))
    emit_bytes(f,"DSHADE",bytes(DSHADE))
    emit_bytes(f,"FLOORSH",bytes(FLOORSH))
    emit_bytes(f,"CEILSH",bytes(CEILSH))
    # cell map
    codemap={'.':0,'p':0,'b':0,'m':0,'x':4,'#':1,'%':1,'=':1,'G':3,'S':5,'D':1,',':2}
    cmap=bytearray()
    for y in range(MH):
        for x in range(MW):
            cmap.append(codemap.get(CELL[(x,y)],1))
    emit_bytes(f,"CELLMAP",bytes(cmap))
    # views: wall bytes for all views
    vw=bytearray()
    for ci in range(len(WALKCELLS)):
        for dr in range(4):
            vw += VIEWS[(ci,dr)][0]
    emit_bytes(f,"VIEWWALL",bytes(vw))
    vdesc=bytearray()
    for vid in range(len(WALKCELLS)*4):
        vdesc += (vid*32).to_bytes(2,'little')
    emit_bytes(f,"VDESC",bytes(vdesc))
    # pit pointers + data
    pitptr=bytearray(); pitdata=bytearray()
    for vid in range(len(WALKCELLS)*4):
        ci,dr = divmod(vid,4)
        _,pitm = VIEWS[(ci,dr)]
        if any(pitm):
            pitptr += len(pitdata).to_bytes(2,'little')
            pitdata += pitm
        else:
            pitptr += b'\x00\x00'
    emit_bytes(f,"PITPTR",bytes(pitptr))
    emit_bytes(f,"PITDATA",bytes(pitdata))
    # gate alt pointers + data
    gptr=bytearray(); gdata=bytearray()
    for vid in range(len(WALKCELLS)*4):
        ci,dr = divmod(vid,4)
        if (ci,dr) in GATEALT:
            w,p = GATEALT[(ci,dr)]
            gptr += len(gdata).to_bytes(2,'little')
            gdata += w + p
        else:
            gptr += b'\x00\x00'
    emit_bytes(f,"GATEPTR",bytes(gptr))
    emit_bytes(f,"GATEDATA",bytes(gdata))
    # entities
    ent=bytearray()
    tmap={'b':0,'w':1,'m':2}
    for (ch,x,y) in ENT:
        ent += bytes([tmap[ch],x,y])
    emit_bytes(f,"ENTITIES",bytes(ent))
    f.write(f"NENT .equ {len(ENT)}\n")
    # key cells
    f.write(f"STARTX .equ {START[0]}\nSTARTY .equ {START[1]}\n")
    f.write(f"EXITX .equ {EXIT[0]}\nEXITY .equ {EXIT[1]}\n")
    f.write(f"SWX .equ {SWITCH[0]}\nSWY .equ {SWITCH[1]}\n")
    f.write(f"GATX .equ {GATE[0]}\nGATY .equ {GATE[1]}\n")
    # screens
    def flat(scr):
        out=bytearray()
        for r in range(30):
            for c in range(32):
                out.append(scr[r][c])
        return bytes(out)
    emit_bytes(f,"SCR_TITLE",flat(TITLE))
    emit_bytes(f,"SCR_CLEAR",flat(CLEAR))
    emit_bytes(f,"SCR_OVER",flat(OVER))
    # projection tables (avoid runtime division)
    proj=bytearray()
    for side in range(-13,14):
        for den in range(1,16):
            v = int(round(side*222.0/den))
            v = max(-127,min(127,v))
            proj.append(v & 0xFF)
    emit_bytes(f,"PROJTBL",bytes(proj))
    floory=bytearray(); baty=bytearray()
    for den in range(1,16):
        floory.append((HORIZON + int(round(104.0/den))) & 0xFF)
        baty.append((HORIZON - int(round(40.0/den))) & 0xFF)
    emit_bytes(f,"FLOORY",bytes(floory))
    emit_bytes(f,"BATY",bytes(baty))
    emit_bytes(f,"BITMASK",bytes([1<<(i&7) for i in range(8)]))
    emit_bytes(f,"BARSEG",bytes([min(16,(h*16+50)//100) for h in range(101)]))
    emit_bytes(f,"DIRVX",bytes([0,1,0,-1]))
    emit_bytes(f,"DIRVY",bytes([-1,0,1,0]))

print("data.s written; CHR tiles:",len(TILES))
print("PITDATA bytes:",len(pitdata),"GATEDATA bytes:",len(gdata),"VIEWWALL:",len(vw))