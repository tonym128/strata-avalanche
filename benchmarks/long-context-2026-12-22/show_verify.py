#!/usr/bin/env python3
"""show_verify.py PREFIX...: per run, ms a round split into drafting and the rest. Drafting takes one of two values from run to
run (about 2.0 or 2.2 ms) whatever the setting, so compare settings by the rest."""
import hashlib
import re
import sys

import run_matrix as rm

for pre in sys.argv[1:]:
    rows = []
    for f in rm.RAW.glob(f"{pre}*.txt"):
        t = f.read_text(errors="replace")
        n, d = re.search(r"^speculation +(\d+) rounds", t, re.M), re.search(r"([\d.]+) ms/round draft", t)
        ms = re.search(r"^decode +(\d+) tokens in ([\d.]+) ms", t, re.M)
        out = re.search(r"^output.*$", t, re.M)
        if n and d and ms:
            r = float(ms[2]) / int(n[1])
            rows.append((r - float(d[1]), r, float(d[1]), int(ms[1]) / float(ms[2]) * 1e3, hashlib.md5(out[0].encode()).hexdigest()[:6] if out else "-", f.stem))
    for a, r, d, s, h, name in sorted(rows):
        print(f"{name:32} rest {a:6.2f}  drafting {d:5.2f}  round {r:6.2f} ms  {s:6.1f} tok/s  text {h}")
