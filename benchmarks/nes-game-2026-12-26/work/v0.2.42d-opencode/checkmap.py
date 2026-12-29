#!/usr/bin/env python3
"""Check map: open-cell count, connectivity (gate closed/open), BFS areas."""
from collections import deque
from rb_data import MAP, WID, HEI, cell

def bfs(open_gate):
    seen = set()
    q = deque([(1, 1)])
    seen.add((1, 1))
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

open_cells = [(x, y) for y in range(HEI) for x in range(WID) if cell(x, y) != '#']
closed = bfs(False)
opened = bfs(True)
print("open cells:", len(open_cells), "-> views ~", len(open_cells) * 4)
print("reachable closed:", len(closed), "open:", len(opened))
missing = [c for c in open_cells if c not in opened]
print("unreachable even open:", missing)
# area flood with pits/doors treated as walls (what the player can stand on)
print()
for y in range(HEI):
    print(MAP[y])