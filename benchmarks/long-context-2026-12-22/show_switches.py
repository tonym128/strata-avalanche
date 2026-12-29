#!/usr/bin/env python3
"""show_switches.py PREFIX: runs grouped by configuration: ms per round, tok/s and whether the output equals the base's."""
import collections
import re
import sys
from pathlib import Path

G = collections.defaultdict(list)
for p in sorted((Path(__file__).parent / "raw").glob(f"{sys.argv[1]}*_r*.txt")):
    t = p.read_text(errors="replace")
    d, s = re.search(r"^decode\s+(\d+) tokens in ([\d.]+) ms", t, re.M), re.search(r"^speculation\s+(\d+) rounds", t, re.M)
    o = re.search(r"^output\s*: (.*)", t, re.M)
    name = re.sub(r"_r\d+(_x\d)?$", "", p.stem)
    G[name].append((float(d[2]) / int(s[1]), int(d[1]) / float(d[2]) * 1e3, o and o[1]) if d and s else None)
base = next((r for n, v in G.items() if n.endswith("base") for r in v if r), None)
bm = [r[0] for n, v in G.items() if n.endswith("base") for r in v if r]
for n, v in sorted(G.items(), key=lambda x: min((r[0] for r in x[1] if r), default=99)):
    ok = [r for r in v if r]
    m = sum(r[0] for r in ok) / len(ok) if ok else 0
    print(f"{n:28} ms/round {' '.join(f'{r[0]:6.2f}' for r in ok):16} {(sum(bm) / len(bm) / m - 1) * 100 if ok and bm else 0:+5.1f}%  tok/s "
          f"{' '.join(f'{r[1]:6.1f}' for r in ok):16} output {'not compared, no base' if not base else 'same' if all(r[2] == base[2] for r in ok) else 'DIFFERS'}"
          f"{'' if len(ok) == len(v) else '  FAILED ' + str(len(v) - len(ok))}")
