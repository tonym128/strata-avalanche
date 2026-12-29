# a simulated good game against every check
import sys, numpy as np
sys.path.insert(0,'/home/tonym/Projects/strata/benchmarks/nes-game-2026-12-26/kit_staged')
import nesrun, check
M=["##########","#...#....#","#.#.#.##.#","#.#...#..#","#.#####.##","#........#","##########"]
class Nes:
    def __init__(s,rom): s.r=[0]*2048; s.f=0; s.pic=np.zeros((240,256,3),np.uint8); s.r[0xF5]=5; s.r[0xF6]=2; s.pos=[1,1]; s.cd=0; s.pp=set(); s.j=0; s.draw()
    def ram(s,a): return s.r[a]
    def draw(s):
        r=np.random.default_rng(s.r[0xF4]*100+s.pos[0]*10+s.pos[1] if s.r[0xF1]==1 else 999+s.r[0xF1]); s.pic=(r.integers(0,5,(30,32)).repeat(8,0).repeat(8,1)[...,None]*50*np.ones(3)).astype(np.uint8); s.pic[::3]//=2; s.pic[:,100:156]//=3
        s.pic[::5,::(3+s.pos[0])]=9
    def run(s,n,bs):
        for _ in range(n):
            r=s.r; r[0xF0]=(r[0xF0]+1)%256; new=set(bs)-s.pp; s.pp=set(bs); s.cd=max(0,s.cd-1); s.j=max(0,s.j-1); s.f+=1
            if r[0xF1]!=1:
                if "start" in new: r[0xF1]=1; r[0xF5]=5; r[0xF6]=2; s.draw()
            elif not s.cd:
                D=[(0,-1),(1,0),(0,1),(-1,0)][r[0xF4]]
                if "left" in new or "right" in new: r[0xF4]=(r[0xF4]+(1 if "right" in new else 3))%4; s.cd=10; s.draw()
                for b,k in (("up",1),("down",-1)):
                    if b in bs:
                        x,y=s.pos[0]+k*D[0],s.pos[1]+k*D[1]
                        if M[y][x]==".": s.pos=[x,y]; s.cd=12; s.draw()
                if "a" in new: s.j=20
                if "b" in new and r[0xF6]: r[0xF6]-=1
                if s.f%400==0: r[0xF5]-=1
                if r[0xF5]==0: r[0xF1]=2
                if s.pos==[1,3]: r[0xF7]=1
                if s.pos==[8,5] and r[0xF7]: r[0xF1]=3
            r[0xF2],r[0xF3]=s.pos
            for i in range(64): r[0x200+4*i]=0xFF
            for i in range(8): r[0x200+4*i:0x204+4*i]=[170+i//2*8-(s.j>0)*9,i+10*((s.cd//5)%2),0,120+i%2*8]
            yield s.pic
    def png(s,p): pass
nesrun.Nes=Nes
import pathlib,tempfile
d=pathlib.Path(tempfile.mkdtemp()); (d/"fight.txt").write_text("90 6:start 60 5:b 30"); (d/"hurt.txt").write_text("90 6:start 3000")
(d/"win.txt").write_text("90 6:start 30 5:right 20 5:right 20 80:up 20 5:left 20 200:up 60")
for f in check.ALL: print("--",f.__name__); f(str(d/"game.nes"))
