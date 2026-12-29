#!/usr/bin/env python3
# Generates chr.bin, views.bin, views.inc, map.inc, entities.inc, screens.bin, screens.inc
import numpy as np
from PIL import Image, ImageDraw
from font import GLYPHS, CHARS

W, H = 256, 240
PLANE = 0.66; CAMH = 0.55; HOR = 120; S = (W/2)/PLANE
MAPW, MAPH = 16, 16

# ---------------- palettes ----------------
PAL = [
    [0x16, 0x27, 0x37],   # 0 rock: brown, tan, pale
    [0x12, 0x21, 0x30],   # 1 ice: dark blue, light blue, white
    [0x00, 0x17, 0x28],   # 2 special: black, red, orange
    [0x30, 0x15, 0x0F],   # 3 hud: white, red, gray
]
RGB = {
 0x00:(0,0,0), 0x0F:(190,190,190), 0x12:(0,40,110), 0x15:(200,40,0),
 0x16:(150,85,25), 0x17:(190,45,40), 0x21:(70,150,235), 0x27:(235,165,105),
 0x28:(245,205,70), 0x30:(250,250,250), 0x37:(240,215,160),
}
RGBLUT=np.zeros((64,3),np.uint8)
for k,v in RGB.items(): RGBLUT[k]=v

# ---------------- map ----------------
grid = [['#']*MAPW for _ in range(MAPH)]
def carve(x0,y0,x1,y1):
    for y in range(y0,y1+1):
        for x in range(x0,x1+1): grid[y][x]='.'
for r in [(1,1,3,3),(6,1,10,4),(12,2,14,3),(7,5,7,8),(5,9,9,11),(1,10,4,10),
          (1,12,3,14),(13,12,14,14),(12,6,14,8)]:
    carve(*r)
for c in [(4,2,5,2),(11,2,11,2),(2,11,2,11),(10,10,10,13),(11,13,12,13),
          (13,4,13,5),(9,5,9,8),(5,10,5,10)]:
    carve(*c)
def put(x,y,ch): grid[y][x]=ch
put(14,13,'E')
put(7,7,'^'); put(9,6,'^')
put(9,11,'K'); put(13,8,'K')
put(11,13,'G')
put(12,7,'T')
put(8,2,'B'); put(13,7,'B'); put(3,10,'B')
put(13,2,'W'); put(2,13,'W')
MAP = [''.join(r) for r in grid]

for i,row in enumerate(MAP): assert len(row)==MAPW, (i,len(row))
from collections import deque
seen=set(); q=[(1,2)]
while q:
    x,y=q.pop()
    if (x,y) in seen: continue
    seen.add((x,y))
    for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
        nx,ny=x+dx,y+dy
        if 0<=nx<MAPW and 0<=ny<MAPH and grid[ny][nx] not in '#' and (nx,ny) not in seen:
            q.append((nx,ny))
assert (14,13) in seen, "exit unreachable"
assert (2,14) in seen, "switch room unreachable"
print("map OK, reachable:", len(seen))

def cell(x,y):
    if x<0 or y<0 or x>=MAPW or y>=MAPH: return '#'
    return grid[y][x]
def open_(x,y): return cell(x,y) not in '#G'

DIRS = [(0,-1),(1,0),(0,1),(-1,0)]  # N E S W

def view_key(cx,cy,d):
    fx,fy = DIRS[d]; rx,ry = DIRS[(d+1)%4]
    F=0; ft=0; x,y=cx+fx,cy+fy
    while F<4:
        c=cell(x,y)
        if c=='#': ft=0; break
        if c=='G': ft=1; break
        if c=='E': ft=3; break
        F+=1; x,y=x+fx,y+fy
    if F==4: ft=0
    def run(sx,sy):
        n=0; x,y=cx+sx,cy+sy
        while n<3 and open_(x,y): n+=1; x,y=x+sx,y+sy
        return n
    L=run(-rx,-ry); R=run(rx,ry)
    pm=0; x,y=cx+fx,cy+fy
    for k in range(4):
        if cell(x,y)=='^': pm |= 1<<k
        if not open_(x,y): break
        x,y=x+fx,y+fy
    return ((L>0)<<11)|((R>0)<<9)|(F<<6)|(ft<<4)|pm

keys={}
for cy in range(MAPH):
    for cx in range(MAPW):
        if not open_(cx,cy): continue
        for d in range(4):
            keys.setdefault(view_key(cx,cy,d),[]).append((cx,cy,d))
# gate-open variants: views whose front wall is the gate, re-rendered with the gate removed
gate_open_keys={}
grid2=[r[:] for r in grid]
grid2[13][11]='.'
def cell2(x,y):
    if x<0 or y<0 or x>=MAPW or y>=MAPH: return '#'
    return grid2[y][x]
def view_key2(cx,cy,d):
    fx,fy = DIRS[d]; rx,ry = DIRS[(d+1)%4]
    F=0; ft=0; x,y=cx+fx,cy+fy
    while F<4:
        c=cell2(x,y)
        if c=='#': ft=0; break
        if c=='E': ft=3; break
        F+=1; x,y=x+fx,y+fy
    if F==4: ft=0
    def run(sx,sy):
        n=0; x,y=cx+sx,cy+sy
        while n<3 and cell2(x,y) not in '#G': n+=1; x,y=x+sx,y+sy
        return n
    L=run(-rx,-ry); R=run(rx,ry)
    pm=0; x,y=cx+fx,cy+fy
    for k in range(4):
        if cell2(x,y)=='^': pm |= 1<<k
        if cell2(x,y) in '#G': break
        x,y=x+fx,y+fy
    return ((L>0)<<11)|((R>0)<<9)|(F<<6)|(ft<<4)|pm
for cy in range(MAPH):
    for cx in range(MAPW):
        if not open_(cx,cy): continue
        for d in range(4):
            k=view_key(cx,cy,d)
            if (k>>4)&3==1:  # front wall is the gate
                gate_open_keys[k]=view_key2(cx,cy,d)
print("unique views:", len(keys), "gate-open variants:", len(gate_open_keys))

# ---------------- textures ----------------
def rock_tex():
    t=np.ones((8,8),int)
    band=[0,1,1,2,1,1,0,1]
    for y in range(8): t[y,:]=band[y]
    t[2,2]=0; t[5,5]=2; t[1,6]=0; t[6,1]=2; t[3,7]=0
    return t
def gate_tex():
    t=np.ones((8,8),int)
    for y in range(8): t[y,:]= 0 if y%4==3 else (2 if y%4==1 else 1)
    t[1,2]=0; t[5,6]=0
    return t
def switch_tex():
    t=np.ones((8,8),int); t[2:6,2:6]=2; t[3:5,3:5]=0
    return t
TEX={'rock':rock_tex(),'gate':gate_tex(),'switch':switch_tex()}

# ---------------- render one view ----------------
def render_view(key):
    L=(key>>11)&3; R=(key>>9)&3; F=(key>>6)&7; ft=(key>>4)&3; pm=key&15
    N=13; C=6
    lm=np.ones((N,N),int)  # 1 rock everywhere, 0 open
    walltype={0:1,1:2,2:3,3:4}[ft]
    for d in range(4):
        if d<F: lm[C-1-d,C]=0
    if F<4: lm[C-1-F,C]=walltype
    for d in range(4):
        if d>=L: lm[C,C-1-d]=1
    for d in range(4):
        if d>=R: lm[C,C+1+d]=1
    img=np.zeros((H,W,3),np.uint8)
    # floor & ceiling with simple gradient + bayer dither
    bayer=np.array([[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]])/16.0
    ys=np.arange(H)[:,None]; xs=np.arange(W)[None,:]
    t=np.clip((ys-HOR)/float(H-HOR),0,1)
    lvl=t*2.0
    idx=np.clip(np.floor(lvl+0.5),0,2).astype(int)
    for c in range(3):
        img[:,:,c]=np.select([idx==0,idx==1],[RGB[PAL[1][0]][c],RGB[PAL[1][1]][c]],default=RGB[PAL[1][2]][c])
    tc=np.clip(ys/HOR,0,1)
    lvlc=tc*1.2
    idxc=np.clip(np.floor(lvlc+0.5),0,1).astype(int)
    above=np.arange(H)<HOR
    for c in range(3):
        col=np.where(idxc==0,RGB[PAL[1][0]][c],RGB[PAL[1][1]][c])
        img[:,:,c][above]=col[above]
    # walls
    for x in range(W):
        camx=2.0*x/W-1.0
        rdx=camx*PLANE; rdy=-1.0
        ddx=abs(1.0/rdx) if rdx!=0 else 1e9
        ddy=abs(1.0/rdy)
        stepx=1 if rdx>0 else -1; stepy=-1
        sdx=0.5*ddx if rdx>0 else (0.5*ddx if rdx<0 else 1e9)
        sdy=0.5*ddy
        mx,my=C,C; side=0; typ=1; hit=False
        for i in range(40):
            if sdx<sdy:
                mx+=stepx; sdx+=ddx; side=0
            else:
                my+=stepy; sdy+=ddy; side=1
            if mx<0 or mx>=N or my<0 or my>=N:
                typ=1; hit=True; pd=8.0; break
            if lm[my,mx]>0:
                typ=lm[my,mx]; hit=True; break
        if not hit: continue
        if side==0: pd=sdx-ddx
        else: pd=sdy-ddy
        if pd<=0.05: pd=0.05
        if pd>7.5: continue
        hline=int(S/pd)
        top=int(HOR-(1.0-CAMH)*S/pd); bot=int(HOR+CAMH*S/pd)
        if pd<1.9: sh=2
        elif pd<3.4: sh=1
        else: sh=0
        if side==1: sh=max(0,sh-1)
        y0,y1=max(0,top),min(H,bot)
        if y1<=y0: continue
        yy=np.arange(y0,y1)
        if typ==4:
            ty=((yy-top)*6)//max(1,hline)
            for j,yv in enumerate(yy):
                cc=2 if (ty[j]%3)!=2 else 1
                if ((x//4)%2==1) and (ty[j]%4==0): cc=1
                img[yv,x]=RGB[PAL[2][cc]]
        else:
            tex=TEX['rock'] if typ==1 else (TEX['gate'] if typ==2 else TEX['switch'])
            ty=((yy-top)*8)//max(1,hline)
            tx=x%8
            v=tex[np.clip(ty,0,7)%8,tx]
            palidx=np.clip(sh+(v==2).astype(int)-(v==0).astype(int),0,2)
            if typ==3:
                colr=np.where((v==2)[:,None],RGBLUT[PAL[2][1]],RGBLUT[np.array(PAL[0])[palidx]])
            else:
                colr=RGBLUT[np.array(PAL[0])[palidx]]
            img[y0:y1,x]=colr
    # pits
    pil=Image.fromarray(img); dr=ImageDraw.Draw(pil)
    for k in range(4):
        if not (pm>>k)&1: continue
        cy0=k; cy1=k+1
        pts=[]
        ok=True
        for cxp,cyp in ((-0.5,cy0+0.5),(0.5,cy0+0.5),(0.5,cy1+0.5),(-0.5,cy1+0.5)):
            if cyp<=0.15: ok=False; break
            sx=W/2+(cxp/cyp)*S
            sy=HOR+CAMH*S/cyp
            pts.append((sx,sy))
        if not ok: continue
        dr.polygon(pts,fill=RGB[PAL[2][0]])
        # spikes: small triangles across the middle
        midy=(pts[0][1]+pts[2][1])/2
        for i in range(4):
            fx0=pts[0][0]+(pts[1][0]-pts[0][0])*(i+0.5)/4
            dr.polygon([(fx0-3,midy+4),(fx0+3,midy+4),(fx0,midy-4)],fill=RGB[PAL[0][1]])
    return pil

# ---------------- tile library ----------------
WORLD_MAX=80
def build_tiles(views):
    from collections import Counter
    cnt=Counter(); viewdata=[]
    for pil in views:
        a=np.asarray(pil)
        regpal=np.zeros((H//16,W//16),int)
        for ry in range(H//16):
            for rx in range(W//16):
                sub=a[ry*16:(ry+1)*16,rx*16:(rx+1)*16].reshape(-1,3).astype(int)
                best=None;bp=0
                for p in range(4):
                    cols=np.array([[0,0,0]]+[RGB[c] for c in PAL[p]])
                    d=((sub[:,None,:]-cols[None,:,:])**2).sum(2).min(1).sum()
                    if best is None or d<best: best=d;bp=p
                regpal[ry,rx]=bp
        viewdata.append((a,regpal))
        for ty in range(H//8):
            for tx in range(W//8):
                pal=regpal[ty//2,tx//2]
                sub=a[ty*8:ty*8+8,tx*8:tx*8+8].reshape(-1,3).astype(int)
                cols=np.array([[0,0,0]]+[RGB[c] for c in PAL[pal]])
                idx=((sub[:,None,:]-cols[None,:,:])**2).sum(2).argmin(1)
                cnt[(pal,idx.astype(np.uint8).tobytes())]+=1
    print("distinct tiles:",len(cnt))
    items=[]; tmap={}; ids={}
    for (pal,bs),c in cnt.most_common():
        arr=np.frombuffer(bs,dtype=np.uint8)
        best=None;bd=10**9;bid=-1
        for n,(p2,a2) in enumerate(items):
            if p2!=pal: continue
            d=int((a2!=arr).sum())
            if d<bd: bd=d;bid=n
        if bid>=0 and (bd<=4 or len(items)>=WORLD_MAX):
            tmap[(pal,bs)]=bid
        else:
            items.append([pal,arr]); tmap[(pal,bs)]=len(items)-1
    order=[(p,a.tobytes()) for p,a in items]
    return order,tmap,viewdata

if __name__=='__main__':
    import json
    from PIL import Image
    def tile(px):
        px=np.asarray(px,np.uint8).reshape(8,8)
        return np.packbits(px&1,axis=1).tobytes()+np.packbits(px>>1,axis=1).tobytes()
    # ---- render all views ----
    skeys=sorted(keys)
    views=[render_view(k) for k in skeys]
    kid={k:i for i,k in enumerate(skeys)}
    saved=[r[:] for r in grid]
    for y in range(MAPH): grid[y]=list(grid2[y])
    gviews=[]; gmap={}
    for ck,gk in gate_open_keys.items():
        gviews.append(render_view(gk)); gmap[ck]=len(skeys)+len(gviews)-1
    grid[:]=saved
    allviews=views+gviews
    print("total views:",len(allviews))
    # ---- tile library ----
    order,tmap,viewdata=build_tiles(allviews)
    NTILE=len(order); assert NTILE<=80,NTILE
    # ---- CHR ----
    chrdata=bytearray(8192)
    for n,(pal,px) in enumerate(order):
        chrdata[n*16:(n+1)*16]=tile(np.frombuffer(px,dtype=np.uint8))
    def put_tile(n,px): chrdata[n*16:(n+1)*16]=tile(px)
    FT=80
    for i,ch in enumerate(CHARS):
        g=GLYPHS[ch]; a=np.zeros((8,8),np.uint8)
        for ry,row in enumerate(g):
            for rx,c in enumerate(row): a[ry,rx]=3 if c=='#' else 0
        put_tile(FT+i,a)
    IT=FT+len(CHARS)   # 122
    y,x=np.mgrid[0:8,0:8]
    heart=(((x-2.5)**2+(y-2.2)**2<4.2)|((x-5.5)**2+(y-2.2)**2<4.2)|((x>=2)&(x<=5)&(y>=3)&(y<=5))|((x==3)&(y==6))|((x==4)&(y==6))|((x==3)&(y==5))|((x==4)&(y==5)))
    put_tile(IT,heart.astype(np.uint8)*3)
    put_tile(IT+1,(heart&(y<6)).astype(np.uint8))
    m2=np.zeros((8,8),np.uint8); m2[1:7,1:7]=3; m2[3:5,1:7]=2; m2[1:7,3:5]=2
    put_tile(IT+2,m2)
    sw=np.zeros((8,8),np.uint8); sw[6,1:7]=3; sw[2:6,4]=3; sw[1:3,3:6]=2
    put_tile(IT+3,sw)
    put_tile(IT+4,(((x-3.5)**2+(y-3.5)**2<9)).astype(np.uint8)*3)
    # HUD bar tiles (palette 3: white,red,gray)
    bar=np.zeros((8,8),np.uint8); bar[2:6,0:8]=3
    put_tile(IT+6,bar)
    bare=np.zeros((8,8),np.uint8); bare[2:6,0:8]=1
    put_tile(IT+7,bare)
    SP=134   # heroine 5 frames x 8 tiles (8x16), even base
    cmap={'.':0,'H':1,'S':2,'J':3,'P':1,'B':2,'W':3,'R':2,'G':1,'D':1,'E':2}
    def a16(rows,w=16):
        a=np.zeros((len(rows),w),np.uint8)
        for ry,row in enumerate(rows):
            for rx,c in enumerate(row[:w]): a[ry,rx]=cmap.get(c,0)
        return a
    def put16(base,arr):
        put_tile(base,arr[0:8,:]); put_tile(base+1,arr[8:16,:])
    def put_h(base,rows):
        a=a16(rows)
        for ty in range(2):
            for tx in range(2):
                put16(base+(ty*2+tx)*2,a[ty*16:(ty+1)*16,tx*8:(tx+1)*8])
    stand=[
    "................",".....HHHHHH.....","....HHHHHHHH....","....HHHHHHHH....",
    "....HHHHHHHH....","....HHHHHHHH....",".....HHHHHH.....","......HHHH......",
    ".....JJJJJJ.....","....JJJJJJJJ....","...JJJJJJJJJJ...","...JJJJJJJJJJ...",
    "...JJJJJJJJJJ...","...JJJJJJJJJJ...","...JJJJJJJJJJ...","...JJJJJJJJJJ...",
    "...SJJJJJJJJS...","...JJJJJJJJJJ...","....JJJJJJJJ....","....PPPPPPPP....",
    "....PPP..PPP....","....PPP..PPP....","....PPP..PPP....","....PPP..PPP....",
    "....PPP..PPP....","....PPP..PPP....","....BBB..BBB....","....BBB..BBB....",
    "................","................","................","................"]
    walk1=[r[:] for r in stand]; walk2=[r[:] for r in stand]
    for i in range(19,26):
        walk1[i]="....PPP........."; walk2[i]=".........PPP...."
    walk1[26]="....BBB........."; walk1[27]="....BBB........."
    walk2[26]=".........BBB...."; walk2[27]=".........BBB...."
    jump=[r[:] for r in stand]
    for i in range(19,28): jump[i]="................"
    jump[19]="....PPPPPPPP...."; jump[20]="...PPP....PPP..."
    jump[7]="...SJJJJJJJJS..."
    shoot=[r[:] for r in stand]
    shoot[16]="...SJJJJJJJJS..."; shoot[17]="....JJJJJJJJ...."
    for fi,fr in enumerate((stand,walk1,walk2,jump,shoot)): put_h(SP+fi*8,fr)
    BAT=SP+40  # 174 even: per frame 4 big tiles + 1 small + 1 pad = 6
    bat_up=["................","D..............D","DD............DD","DDD..DDDD..DDD.","DDDD.DRRR.DDDD.",
    ".DDD.DRRR.DDD..","..DDDRRRRDDD...","...DDRRRRDD....","....DRWWRD.....",".....DRRD......",
    "......DD.......","................","................","................","................","................"]
    bat_dn=["................","................","D..............D","DD............DD","DDD..DDDD..DDD.",
    ".DDDD.DRRR.DDDD.","..DDD.DRRR.DDD..","...DDDRRRRDDD...","....DDRRRRDD....",".....DRWWRD.....",
    "......DRRD......",".......DD.......","................","................","................","................"]
    wolf1=["................","................","................",".....GG.........","....GGGG........",
    "...GGGGGG.......","..GGWWGGGG......",".GGGGGGGGGG.....",".GGGGGGGGGGG....","..GGGGGGGGGG....",
    "...GG..GG..GG...","...GG..GG..GG...","..GG...GG...GG..","................","................","................"]
    wolf2=[r[:] for r in wolf1]
    wolf2[10]="....GG..GG..GG.."; wolf2[11]="....GG..GG..GG.."; wolf2[12]="...GG...GG...GG."
    def put_small(base,rows):
        a=a16(rows); put_tile(base,a[4:12,4:12])
    for fi,fr in enumerate((bat_up,bat_dn)):
        a=a16(fr); b=BAT+fi*6
        put16(b,a[:,0:8]); put16(b+2,a[:,8:16]); put_small(b+4,fr)
    WOLF=BAT+12
    for fi,fr in enumerate((wolf1,wolf2)):
        a=a16(fr); b=WOLF+fi*6
        put16(b,a[:,0:8]); put16(b+2,a[:,8:16]); put_small(b+4,fr)
    BULLET=IT+5
    assert WOLF+12<=256
    open('/work/chr.bin','wb').write(bytes(chrdata))
    # ---- RLE views (full 30 rows + 64 attr bytes) ----
    def rle(seq):
        out=bytearray(); i=0
        while i<len(seq):
            v=seq[i]; n=1
            while i+n<len(seq) and seq[i+n]==v and n<255: n+=1
            out.append(n); out.append(v); i+=n
        return bytes(out)
    stream=bytearray(); offsets=[]
    for (a,regpal) in viewdata:
        tiles=np.zeros((H//8,W//8),np.uint8)
        for ty in range(H//8):
            for tx in range(W//8):
                pal=regpal[ty//2,tx//2]
                sub=a[ty*8:ty*8+8,tx*8:tx*8+8].reshape(-1,3).astype(int)
                cols=np.array([[0,0,0]]+[RGB[c] for c in PAL[pal]])
                idx=((sub[:,None,:]-cols[None,:,:])**2).sum(2).argmin(1)
                tiles[ty,tx]=tmap[(pal,idx.astype(np.uint8).tobytes())]
        att=np.zeros((8,8),np.uint8)
        for by in range(8):
            for bx in range(8):
                r0=min(by*2,14); r1=min(by*2+1,14)
                q=[regpal[r0,bx*2],regpal[r0,min(bx*2+1,7)],regpal[r1,bx*2],regpal[r1,min(bx*2+1,7)]]
                att[by,bx]=q[0]|(q[1]<<2)|(q[2]<<4)|(q[3]<<6)
        seq=list(tiles.flatten())+list(att.flatten())
        offsets.append(len(stream)); stream+=rle(seq)
    print("RLE stream size:",len(stream))
    open('/work/views.bin','wb').write(bytes(stream))
    json.dump({"offsets":offsets,"ntiles":NTILE,"nviews":len(allviews),
               "gate_open":{str(k):v for k,v in gmap.items()}},open('/work/views.json','w'))
    import struct
    open('/work/viewofs.bin','wb').write(b''.join(struct.pack('<H',o) for o in offsets))
    fm=bytearray([80]*256)
    for i,ch in enumerate(CHARS): fm[ord(ch)]=80+i
    open('/work/fontmap.bin','wb').write(bytes(fm))
    tab=bytearray(2048)
    for i in range(1024): tab[2*i]=0xFF; tab[2*i+1]=0xFF
    for cy in range(MAPH):
        for cx in range(MAPW):
            if not open_(cx,cy): continue
            for d in range(4):
                k=view_key(cx,cy,d); vi=kid[k]; gvi=gmap.get(k,vi)
                e=(cy*MAPW+cx)*4+d
                tab[2*e]=vi; tab[2*e+1]=gvi
    open('/work/viewtab.bin','wb').write(bytes(tab))
    open('/work/map.bin','wb').write((''.join(MAP)).encode())
    ents=[]
    for yy in range(MAPH):
        for xx in range(MAPW):
            c=grid[yy][xx]
            if c=='B': ents.append((0,xx,yy))
            elif c=='W': ents.append((1,xx,yy))
            elif c=='K': ents.append((2,xx,yy))
            elif c=='T': ents.append((3,xx,yy))
    json.dump(ents,open('/work/ents.json','w'))
    eb=bytearray()
    for (t,x,y) in ents: eb+=bytes([t,x,y])
    open('/work/ents.bin','wb').write(bytes(eb))
    for i,p in enumerate(allviews): p.save(f"/work/prev/view_{i:02d}.png")
    print("ents:",ents)
    print("done")
