#!/usr/bin/env python3
"""Decode speed and tokens per round per model, over many replies, from server engine logs.
Usage: drafts.py LOG [LOG ...]      tokens per round = generated / (generated - accepted drafts)"""
import random, re, sys
R = re.compile(r"serve: prompt (\d+) tokens .*?, (\d+) generated in ([\d.]+) ms \([\d.]+ tok/s\), drafts accepted (\d+) of (\d+)")
random.seed(1)
print(f"{'log':34s} replies  tokens  tok/round (95% range)  ms/round  tok/s")
for p in sys.argv[1:]:
    v = [(int(m[2]), float(m[3]), int(m[4])) for m in map(R.search, open(p, errors="replace")) if m]
    v = [x for x in v if x[0] >= 30]
    if not v:
        print(p, "no replies"); continue
    def tr(s): return sum(x[0] for x in s) / sum(x[0] - x[2] for x in s)
    b = sorted(tr(random.choices(v, k=len(v))) for _ in range(1000))
    g, ms, rounds = sum(x[0] for x in v), sum(x[1] for x in v), sum(x[0] - x[2] for x in v)
    print(f"{p[-34:]:34s} {len(v):6d} {g:8d}  {tr(v):.2f} ({b[25]:.2f}-{b[974]:.2f})        {ms / rounds:6.1f}  {1000 * g / ms:6.1f}")
