#!/usr/bin/env python3
"""Build a compact FROSTBOUND map, validate connectivity + feature gating."""
from collections import deque

WID, HEI = 13, 11
g = [['#'] * WID for _ in range(HEI)]

def room(x0, y0, x1, y1):
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            g[y][x] = '.'

def cell_set(cells, ch):
    for x, y in cells:
        g[y][x] = ch

# entrance (start)
room(1, 1, 2, 2)
# corridor A east
for x in (3, 4, 5, 6):
    g[1][x] = '.'
# corridor B down into hall
g[2][6] = '.'; g[3][6] = '.'
# ice hall (larger area)
room(4, 4, 8, 5)
# switch room + link
room(1, 4, 2, 5)
g[4][3] = '.'
# chasm corridor east from hall, with a pit to jump
g[5][9] = '.'; g[5][10] = '.'; g[5][11] = '.'
# drop + gate (only route to exit)
g[6][11] = '.'
# exit hall (south), reachable ONLY via the gate
room(8, 8, 11, 9)

# features
g[1][1] = 'H'          # start
g[4][1] = 'S'          # switch plate
g[5][10] = 'v'         # pit gap (jump)
g[7][11] = 'G'         # gate
g[9][11] = 'E'         # exit floor (stage clear when reached)
g[9][12] = 'D'         # exit door (solid wall, drawn as door)
MAP = [''.join(r) for r in g]
for r in MAP:
    assert len(r) == WID, (len(r), r)

def ch(x, y):
    return MAP[y][x] if 0 <= x < WID and 0 <= y < HEI else '#'

def bfs(start, open_gate, pass_pit=True):
    seen = {start}; q = deque([start])
    while q:
        x, y = q.popleft()
        for dx, dy in ((1,0),(-1,0),(0,1),(0,-1)):
            nx, ny = x+dx, y+dy
            c = ch(nx, ny)
            if c == '#': continue
            if c == 'G' and not open_gate: continue
            if (nx, ny) not in seen:
                seen.add((nx, ny)); q.append((nx, ny))
    return seen

open_cells = [(x,y) for y in range(HEI) for x in range(WID) if ch(x,y) != '#']
print('\n'.join(MAP))
print("open cells:", len(open_cells), "-> views ~", len(open_cells)*4)
closed = bfs((1,1), False)
opened = bfs((1,1), True)
print("reachable gate-closed:", len(closed), " gate-open:", len(opened))
unreach = [c for c in open_cells if c not in opened]
print("unreachable even open:", unreach)
# gate must block exit: E reachable open, not closed
print("E reachable closed?", (11,8) in closed, " open?", (11,8) in opened)
# switch reachable before gate (closed)
print("S reachable closed?", (1,4) in closed)
# exit the (11,8) in open set
print("E in open:", (11,8) in opened)