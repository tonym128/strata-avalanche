#!/usr/bin/env python3
"""check.py ROM STAGE: plays the ROM and checks stages 1..STAGE. Prints one line a check; exit code 0 = all passed.
Stages 5 and 6 also play your own button scripts (nesrun.py syntax, from reset): fight.txt, hurt.txt, win.txt next to the ROM."""
import random
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
F0, STATE, X, Y, DIR, HEALTH, ENEMIES, GATE = range(0xF0, 0xF8)
res: list[bool] = []


def ok(good, text: str) -> None:
    res.append(bool(good))
    print("PASS" if good else "FAIL", text)


class Play:
    def __init__(self, rom: str):
        from nesrun import Nes
        self.n, self.frozen, self.seen = Nes(rom), 0, set()

    def __getitem__(self, a: int) -> int:
        return self.n.ram(a)

    def go(self, frames: int, buttons=(), each=None):
        """Runs; counts the longest time $F0 stood still."""
        still, last = 0, self[F0]
        for _ in self.n.run(frames, list(buttons)):
            still = 0 if self[F0] != last else still + 1
            last = self[F0]
            self.frozen = max(self.frozen, still)
            if self[STATE] == 1:
                self.seen.add((self[X], self[Y], self[DIR]))
            if each:
                each()
        return self.n.pic.copy()

    def begin(self):
        self.go(90)
        self.go(6, ["start"])
        return self.go(120)

    def alive(self):
        """Back into play after a game over."""
        for _ in range(3):
            if self[STATE] == 1:
                return
            self.go(6, ["start"])
            self.go(120)

    def script(self, path: str, each) -> bool:
        p = Path(path)
        if not p.exists():
            ok(False, f"{p.name} exists: a button script for nesrun.py that starts at reset")
            return False
        for s in p.read_text().split():
            f, _, b = s.partition(":")
            self.go(min(int(f), 3000), [x for x in b.lower().split("+") if x], each)
        return True


def colours(p) -> int:
    return len(np.unique(p.reshape(-1, 3), axis=0))


def tiles(p) -> int:
    t = p[:240, :256].reshape(30, 8, 32, 8, 3).swapaxes(1, 2).reshape(960, -1)
    return len(np.unique(t, axis=0))


def differ(a, b) -> float:
    return float((a != b).any(-1).mean() * 100)


def stage1(rom):
    g = Play(rom)
    t = g.go(90)
    ok(colours(t) >= 3, f"title screen: at least 3 colours (has {colours(t)})")
    ok(g[STATE] == 0, f"$F1 is 0 on the title screen (is {g[STATE]})")
    g.go(6, ["start"])
    p = g.go(120)
    ok(g[STATE] == 1, f"START begins the game: $F1 is 1 (is {g[STATE]})")
    ok(differ(t, p) > 5, f"the picture changes after START ({differ(t, p):.0f}% of it)")
    g.go(400)
    ok(g.frozen <= 4, f"the game never freezes: $F0 counts every frame (longest stop {g.frozen} frames)")


def stage2(rom):
    g = Play(rom)
    p = g.begin()
    ok(colours(p) >= 4, f"cave view: at least 4 colours (has {colours(p)})")
    ok(tiles(p) >= 24, f"cave view: at least 24 different 8x8 tiles on the screen (has {tiles(p)})")
    b = p[40:200].reshape(160, 256, 3).astype(int).sum(-1)
    ok(abs(b[:, 100:156].mean() - (b[:, :40].mean() + b[:, 216:].mean()) / 2) > 20, "the middle (depth) is clearly lighter or darker than the side walls")
    q = g.go(90)
    ok(differ(p, q) < 6, f"the picture is steady when no button is pressed ({differ(p, q):.0f}% changed)")


def stage3(rom):
    g = Play(rom)
    g.begin()
    views, r = {}, random.Random(5)
    for d in ("left",) * 4 + ("right",) * 4:
        g.alive()
        g.go(6, [d])
        g.go(50)
    for _ in range(80):
        g.alive()
        g.go(r.choice((8, 20, 40)), [r.choice(("up", "up", "up", "left", "right", "down"))])
        p = g.go(50)
        if g[STATE] == 1:
            views.setdefault((g[X], g[Y], g[DIR]), p)
    cells = {k[:2] for k in g.seen}
    ok(g.frozen <= 4, f"no freeze while walking and turning at random (longest stop {g.frozen} frames)")
    ok(len(cells) >= 6, f"walking changes the cell $F2,$F3: at least 6 cells reached at random (reached {len(cells)})")
    ok({k[2] for k in g.seen} == {0, 1, 2, 3}, f"left/right turn her: $F4 takes the values 0-3 (saw {sorted({k[2] for k in g.seen})})")
    pics = len({v[:200].tobytes() for v in views.values()})
    ok(pics >= 5, f"the view follows cell and direction: at least 5 different views (saw {pics} in {len(views)} places)")
    for _ in range(4):
        g.alive()
        g.go(500, ["up"])
        a = (g[X], g[Y])
        g.go(100, ["up"])
        if (g[X], g[Y]) == a:
            break
    ok((g[X], g[Y]) == a, "a wall stops her when up is held")


def stage4(rom):
    g = Play(rom)
    g.begin()

    def body():
        o = [(g[0x200 + 4 * i], g[0x201 + 4 * i], g[0x203 + 4 * i]) for i in range(64)]
        return [s for s in o if s[0] < 0xEF and 80 <= s[2] <= 168 and s[0] >= 90]

    b = body()
    w, h = (max(s[2] for s in b) - min(s[2] for s in b) + 8, max(s[0] for s in b) - min(s[0] for s in b) + 8) if b else (0, 0)
    ok(w >= 16 and h >= 24, f"the heroine stands in the lower middle, at least 16x24 pixels of sprites (is {w}x{h})")
    sets, top = set(), []
    for d in ("up", "down", "left", "up", "up"):
        g.go(40, [d], lambda: sets.add(tuple(sorted(s[1] for s in body()))))
    ok(len(sets) >= 2, f"she is animated: other sprite tiles while walking (saw {len(sets)} sets)")
    g.go(60)
    y0 = min((s[0] for s in body()), default=0)
    g.go(6, ["a"], lambda: top.append(min((s[0] for s in body()), default=255)))
    g.go(50, (), lambda: top.append(min((s[0] for s in body()), default=255)))
    ok(y0 - min(top) >= 6, f"A makes her jump: the sprites rise at least 6 pixels (rose {y0 - min(top)})")
    ok(g.frozen <= 4, f"no freeze (longest stop {g.frozen} frames)")


def stage5(rom):
    d = Path(rom).parent
    g, v = Play(rom), []
    if g.script(d / "fight.txt", lambda: v.append((g[STATE], g[ENEMIES]))):
        e = [n for st, n in v if st == 1]
        ok(e and max(e) >= 2, f"$F6: at least 2 enemies in play (saw {max(e, default=0)})")
        ok(e and e[-1] < max(e), "fight.txt: shooting with B kills an enemy, $F6 goes down")
        ok(g.frozen <= 4, f"no freeze in fight.txt (longest stop {g.frozen} frames)")


def stage5b(rom):
    d = Path(rom).parent
    g, v = Play(rom), []
    if g.script(d / "hurt.txt", lambda: v.append((g[STATE], g[HEALTH]))):
        h = [n for st, n in v if st == 1]
        ok(h and min(h) < h[0], "hurt.txt: enemies hurt her, $F5 goes down")
        ok(v and v[-1][0] == 2, f"hurt.txt ends with game over, $F1 is 2 (is {v[-1][0] if v else None})")
        g.go(60)
        g.go(6, ["start"])
        g.go(120)
        if g[STATE] == 0:
            g.go(6, ["start"])
            g.go(120)
        ok(g[STATE] == 1, "START after game over begins again")
        ok(g.frozen <= 4, f"no freeze in hurt.txt (longest stop {g.frozen} frames)")


def stage6(rom):
    g, v = Play(rom), []
    if g.script(Path(rom).parent / "win.txt", lambda: v.append((g[STATE], g[GATE]))):
        e = [n for st, n in v if st == 1]
        ok(e and e[0] == 0 and 1 in e, "win.txt: the switch opens the gate, $F7 goes from 0 to 1")
        ok(v and v[-1][0] == 3, f"win.txt ends at the exit door with STAGE CLEAR, $F1 is 3 (is {v[-1][0] if v else None})")
        n = len({k[:2] for k in g.seen})
        ok(n >= 12, f"the way leads through at least 12 cells (went through {n})")
        ok(g.frozen <= 4, f"no freeze in win.txt (longest stop {g.frozen} frames)")


ALL = [stage1, stage2, stage3, stage4, stage5, stage5b, stage6]
if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--one":
        ALL[int(sys.argv[2])](sys.argv[3])
        sys.exit(0 if res and all(res) else 1)
    if len(sys.argv) != 3 or not sys.argv[2].isdigit():
        sys.exit(__doc__)
    k, bad = int(sys.argv[2]), 0
    for i in range({5: 6, 6: 7}.get(k, k)):
        print(f"-- stage {[1, 2, 3, 4, 5, 5, 6][i]}", flush=True)
        r = subprocess.run([sys.executable, __file__, "--one", str(i), sys.argv[1]], timeout=100)
        bad += r.returncode != 0
    print("ALL CHECKS PASSED" if not bad else "NOT YET: see the FAIL lines")
    sys.exit(bad > 0)
