#!/usr/bin/env python3
"""Decode speed of agent sessions from the engine logs. Usage: show_agent.py REF RUN..."""
import re
import sys

import code_eval as ce

ref = None
for q in sys.argv[1:]:
    t = (ce.OUT / f"{q}.engine.log").read_text(errors="replace")
    m = [tuple(map(int, x)) for x in re.findall(r"tok/s\), (\d+) generated in (\d+) ms .*?drafts accepted (\d+) of", t)]
    if not m:
        print(f"{q:14} no replies")
        continue
    ref = ref or m
    n = min(len(m), len(ref))
    same = sum(a[0] == b[0] for a, b in zip(m, ref))
    g, ms, acc = (sum(x[i] for x in m[:n]) for i in range(3))
    base = sum(x[0] for x in ref[:n]) / sum(x[1] for x in ref[:n])
    print(f"{q:14} replies {len(m):4} ({same} as long as the reference's)  {g / ms * 1e3:6.1f} tok/s  {g / (g - acc):.2f} tok/round  "
          f"{ms / (g - acc):5.2f} ms/round  x{g / ms / base:.3f} over the first {n}, "
          f"GPU paused {sum(map(int, re.findall(r'paused the GPU for ([0-9]+) ms during', t))) / 1e3:.1f} s in "
          f"{len(re.findall(r'paused the GPU for [0-9]+ ms during', t))} replies")
