#!/usr/bin/env python3
# Validate the stage map: start->exit reachable, pit/gate/switch present, >=12 areas.
MAP = [
    "##################",
    "#D.......#........#",
    "#.#####. #.######.#",
    "#.#...#.  #.#....#.#",
    "#.#.#.#.   #.#.#..#.#",
    "#...#.#.    #.#.#..#.#",
]
# The above is a placeholder; real map below.
MAP = [
    "##################",
    "#D...............#",
    "#.####.###.#####.#",
    "#....#.#S#.#...#.#",
    "#.##.#.#.#.#.#.#.#",
    "#.#..#...#...#...#",
    "#.#.####.#####.###",
    "#.#....P.......#.#",
    "#.####.#####.###.#",
    "#....#.G...#...#.#",
    "#.####.###.#####.#",
    "#@...............#",
    "##################",
]
W = len(MAP[0]); H = len(MAP)
assert all(len(r) == W for r in MAP), [len(r) for r in MAP]
start = exitc = None
pits = gates = switches = 0
for y, row in enumerate(MAP):
    for x, c in enumerate(row):
        if c == '@': start = (x, y)
        if c == 'D': exitc = (x, y)
        if c == 'P': pits += 1
        if c == 'G': gates += 1
        if c == 'S': switches += 1
print("W,H", W, H, "start", start, "exit", exitc, "pits", pits, "gates", gates, "switches", switches)

def walkable(c):
    return c in '.@DS'  # gate closed blocks; pit blocks normal walk

# BFS treating gate as wall (closed) and pit as wall
from collections import deque
def bfs(s, t, allow_pit=False, open_gate=False):
    seen = {s}; q = deque([s])
    while q:
        x, y = q.popleft()
        if (x, y) == t: return True
        for dx, dy in ((1,0),(-1,0),(0,1),(0,-1)):
            nx, ny = x+dx, y+dy
            if 0 <= nx < W and 0 <= ny < H and (nx,ny) not in seen:
                c = MAP[ny][nx]
                ok = walkable(c)
                if allow_pit and c == 'P': ok = True
                if open_gate and c == 'G': ok = True
                if ok:
                    seen.add((nx,ny)); q.append((nx,ny))
    return False

print("start->exit (gate closed, no pit):", bfs(start, exitc))
print("start->exit (gate open):", bfs(start, exitc, open_gate=True))
print("start->exit (gate open + pit jumpable):", bfs(start, exitc, allow_pit=True, open_gate=True))