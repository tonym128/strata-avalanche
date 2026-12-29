#!/usr/bin/env python3
"""FROSTFANG CHR: 8KB = 2 pattern tables.
Table0 (bg, offset 0): tiles 0..63  -> font(0-27), 3D tiles(28-47), HUD(48-55)
Table1 (sprites, offset 4096): tiles 64.. -> heroine, bat, wolf, medkit, bullet, fx
"""
import numpy as np

def tile(px):
    px = np.asarray(px, np.uint8).reshape(8, 8)
    return np.packbits(px & 1, axis=1).tobytes() + np.packbits(px >> 1, axis=1).tobytes()

y, x = np.mgrid[0:8, 0:8]
def rows_to_arr(rows):
    a = np.zeros((8,8), np.uint8)
    for r in range(8):
        for c in range(8):
            a[r,c] = (rows[r] >> (7-c)) & 1
    return a
bg = []

# ---- font 0..27 : A-Z(0-25), space(26), !(27) ----
G = {
'A':[0x18,0x24,0x42,0x42,0x7E,0x42,0x42,0x00],'B':[0x7C,0x42,0x7C,0x42,0x42,0x7C,0x00,0x00],
'C':[0x3C,0x42,0x40,0x40,0x40,0x3C,0x00,0x00],'D':[0x78,0x44,0x42,0x42,0x44,0x78,0x00,0x00],
'E':[0x7E,0x40,0x7C,0x40,0x40,0x7E,0x00,0x00],'F':[0x7E,0x40,0x7C,0x40,0x40,0x40,0x00,0x00],
'G':[0x3C,0x42,0x40,0x4E,0x42,0x3C,0x00,0x00],'H':[0x42,0x42,0x7E,0x42,0x42,0x42,0x00,0x00],
'I':[0x3E,0x08,0x08,0x08,0x08,0x3E,0x00,0x00],'J':[0x1E,0x04,0x04,0x04,0x44,0x38,0x00,0x00],
'K':[0x44,0x48,0x70,0x48,0x44,0x42,0x00,0x00],'L':[0x40,0x40,0x40,0x40,0x40,0x7E,0x00,0x00],
'M':[0x42,0x66,0x5A,0x5A,0x42,0x42,0x00,0x00],'N':[0x42,0x62,0x52,0x4A,0x46,0x42,0x00,0x00],
'O':[0x3C,0x42,0x42,0x42,0x42,0x3C,0x00,0x00],'P':[0x7C,0x42,0x42,0x7C,0x40,0x40,0x00,0x00],
'Q':[0x3C,0x42,0x42,0x4A,0x44,0x3A,0x00,0x00],'R':[0x7C,0x42,0x42,0x7C,0x48,0x44,0x00,0x00],
'S':[0x3C,0x42,0x40,0x3C,0x02,0x42,0x3C,0x00],'T':[0x7F,0x08,0x08,0x08,0x08,0x08,0x00,0x00],
'U':[0x42,0x42,0x42,0x42,0x42,0x3C,0x00,0x00],'V':[0x42,0x42,0x42,0x42,0x24,0x18,0x00,0x00],
'W':[0x42,0x42,0x5A,0x5A,0x66,0x42,0x00,0x00],'X':[0x42,0x24,0x18,0x18,0x24,0x42,0x00,0x00],
'Y':[0x42,0x24,0x18,0x08,0x08,0x08,0x00,0x00],'Z':[0x7E,0x04,0x08,0x10,0x20,0x7E,0x00,0x00],
' ':[0,0,0,0,0,0,0,0],'!':[0x08,0x08,0x08,0x08,0x00,0x08,0x00,0x00],
}
order = "ABCDEFGHIJKLMNOPQRSTUVWXYZ !".replace(" ","")  # placeholder
letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
for i,ch in enumerate(letters): bg.append(rows_to_arr(G[ch]))
bg.append(rows_to_arr(G[' ']))   # 26
bg.append(rows_to_arr(G['!']))   # 27

# ---- 3D tiles 28..47 ----
def solid(c): return np.full((8,8),c,np.uint8)
def brick(c1,c2):
    t=np.full((8,8),c1,np.uint8)
    t[3,:]=c2; t[7,:]=c2; t[:,3]=c2; t[:,7]=c2
    return t
def checker(c1,c2):
    return np.where(((x+y)%2)==0,c1,c2).astype(np.uint8)
def floorT(c1,c2):
    t=np.full((8,8),c1,np.uint8); t[3,:]=c2; t[:,4]=c2; return t
def ceilT(c): 
    t=np.full((8,8),c,np.uint8); t[0,:]=max(0,c-1); return t
# 28 wall light, 29 wall mid, 30 wall dark, 31 wall brick, 32 floor light, 33 floor mid,
# 34 floor dark, 35 ceil, 36 gate, 37 door, 38 switch, 39 pit, 40-47 shades
bg += [solid(1),solid(2),solid(0),brick(1,0),floorT(2,1),floorT(1,0),solid(0),ceilT(3),
       solid(3),solid(1),checker(1,2),checker(0,1),solid(2),solid(3),checker(2,3),solid(0)]
# trim/pad to 48
while len(bg)<48: bg.append(solid(0))

# ---- HUD tiles 48..55 ----
def blank(): return np.zeros((8,8),np.uint8)
heart_full = rows_to_arr([0x00,0x66,0x99,0x99,0x99,0x5A,0x3C,0x18])
heart_empty= rows_to_arr([0x00,0x66,0x99,0x99,0x99,0x5A,0x3C,0x18])
bar_full = np.full((8,8),3,np.uint8)
bar_bg   = np.full((8,8),1,np.uint8)
medicon  = rows_to_arr([0x00,0x3C,0x7E,0x7E,0x3C,0x18,0x00,0x00])
arrow    = rows_to_arr([0x08,0x1C,0x3E,0x7F,0x3E,0x1C,0x08,0x00])
bg += [blank(), heart_full, bar_bg, bar_full, blank(), medicon, arrow, blank()]
while len(bg)<64: bg.append(np.zeros((8,8),np.uint8))

out = b"".join(tile(t) for t in bg[:64]).ljust(4096, b"\0")

# ---- sprite table (offset 4096) ----
sp = []
# heroine 8x16 frames: we build as 8x8 tiles; frame = top tile + bottom tile
# Simple heroine from behind: hair, body, legs. colors: 1=skin? use 1=coat,2=hair,3=skin
def hero_top(phase):
    t=np.zeros((8,8),np.uint8)
    t[0:3,2:6]=2      # hair
    t[2:4,1:7]=1      # shoulders/coat
    t[3:5,3:5]=3      # neck
    return t
def hero_bot(phase):
    t=np.zeros((8,8),np.uint8)
    if phase==0:
        t[0:4,2:4]=1; t[0:4,4:6]=1   # legs together
        t[4:6,1:3]=3; t[4:6,5:7]=3   # boots
    else:
        t[0:3,1:3]=1; t[1:4,5:7]=1   # legs apart (walk)
        t[3:5,0:2]=3; t[4:6,6:8]=3
    return t
# tiles: 64=hero stand top,65=hero stand bot,66=hero walk1 top,67=hero walk1 bot,
# 68=hero walk2 top,69=hero walk2 bot, 70=hero jump, 71=hero shoot
sp += [hero_top(0),hero_bot(0),hero_top(1),hero_bot(1),hero_top(1),hero_bot(2),
       np.zeros((8,8),np.uint8),np.zeros((8,8),np.uint8)]
# bat (72,73): small flying
bat1=np.zeros((8,8),np.uint8); bat1[2:5,0:8]=1; bat1[3,1:7]=3
bat2=np.zeros((8,8),np.uint8); bat2[2:5,1:7]=1; bat2[3,0:8]=3
sp += [bat1,bat2]
# wolf (74,75): 8x8 body
wolf1=np.zeros((8,8),np.uint8); wolf1[3:6,1:7]=2; wolf1[2:4,5:8]=2; wolf1[4,6]=3
wolf2=np.zeros((8,8),np.uint8); wolf2[3:6,1:7]=2; wolf2[2:4,0:3]=2; wolf2[4,2]=3
sp += [wolf1,wolf2]
# medkit (76): white box red cross
med=np.zeros((8,8),np.uint8); med[1:7,1:7]=3; med[3:5,2:6]=0; med[2:6,3:5]=0
sp += [med]
# bullet (77)
bul=np.zeros((8,8),np.uint8); bul[3:5,3:5]=3
sp += [bul]
# fx/explosion (78)
fx=np.zeros((8,8),np.uint8); fx[1:7,1:7]=1; fx[2:6,2:6]=3
sp += [fx]
while len(sp)<256: sp.append(np.zeros((8,8),np.uint8))

out += b"".join(tile(t) for t in sp[:192]).ljust(4096, b"\0")
open("chr.bin","wb").write(out)
print("chr.bin", len(out))