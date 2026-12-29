#!/usr/bin/env python3
"""Build the FROSTBOUND map from rooms/corridors, validate it, print it."""
from collections import deque

WID, HEI = 16, 11

def build():
    g = [['#'] * WID for _ in range(HEI)]
    def room(x0, y0, x1, y1):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                g[y][x] = '.'
    def corr(pts):
        for x, y in pts:
            g[y][x] = '.'
    room(1, 1, 2, 2)          # entrance 2x2
    corr([(3, 1), (4, 1), (5, 1)])          # east corridor
    corr([(6, 1), (7, 1)])                  # bat neck
    corr([(7, 2), (7, 3)])                  # drop into hall
    room(6, 4, 9, 6)          # ice hall 4x3
    corr([(5, 5), (4, 5), (3, 5)])          # west to switch room
    room(1, 4, 3, 5)          # switch room 3x2 (overlap ok)
    corr([(10, 5), (11, 5), (12, 5)])       # east chasm corridor
    g[5][11] = 'v'            # pit gap in chasm corridor
    corr([(13, 5), (13, 6)])  # down to gate way
    g[6][13] = 'G'            # gate
    corr([(13, 7), (13, 8)])  # wolf den approach
    room(11, 7, 14, 8)        # wolf den 4x2
    corr([(10, 7), (9, 7), (8, 7)])         # hall south -> wolf den? (alt route)
    corr([(9, 8), (9, 9), (9, 8)])          # (noop keep)
    room(7, 9, 10, 9)         # exit hall
    g[9][11] = 'E'            # exit floor in front of door
    g[1][10] = '#'            # rewall? no
    return g

MAP = [''.join(r) for r in build()]
for r in MAP:
    assert len(r) == WID, r

if __name__ == '__main__':
    cell = lambda x, y: MAP[y][x] if 0 <= x < WID and 0 <= y < HEI else '#'
    for y in range(HEI):
        print(MAP[y])
    open_cells = [(x, y) for y in range(HEI) for x in range(WID) if cell(x, y) != '#']
    print("open cells:", len(open_cells))
    def bfs(open_gate):
        seen = {(1, 1)}
        q = deque([(1, 1)])
        while q:
            x, y = q.popleft()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                c = cell(nx, ny)
                if c == '#':
                    continue
                if c == 'G' and not open_gate:
                    continue
                if (nx, ny) not in seen:
                    seen.add((nx, ny))
                    q.append((nx, ny))
        return seen
    closed, opened = bfs(False), bfs(True)
    print("reachable closed:", len(closed), "open:", len(opened))
    print("unreachable even open:", [c for c in open_cells if c not in opened])
    print("closed-only blocked:", [c for c in opened if c not in closed])