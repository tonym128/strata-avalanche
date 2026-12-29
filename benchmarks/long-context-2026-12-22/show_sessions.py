#!/usr/bin/env python3
"""show_sessions.py REF SETTING...: IQ2_M agent sessions side by side: speed, tasks solved, prompt reading, driver pauses."""
import json
import re
import statistics as st
import sys


def log(q):
    return open(f"code_eval/I2M+{q}.engine.log", errors="replace").read()


def replies(t):
    return [tuple(map(int, x)) for x in re.findall(r"tok/s\), (\d+) generated in (\d+) ms .*?drafts accepted (\d+) of", t)]


ref = replies(log(sys.argv[1]))
for q in sys.argv[1:]:
    t = log(q)
    m = replies(t)
    if not m:
        print(f"{q:9} no replies: {t.strip().splitlines()[-1][:200]}")
        continue
    r = [json.loads(x) for x in open(f"agent_eval/I2M+{q}.jsonl")]
    big = [x[1] / max(1, x[0] - x[2]) for x in m if x[0] >= 100]
    rd = [tuple(map(int, x)) for x in re.findall(r"\+ (\d+) read in (\d+) ms", t)]
    pa = [int(x) for x in re.findall(r"paused the GPU for (\d+) ms", t)]
    print(f"{q:9} solved {sum(x['solved'] for x in r)}/{len(r)}  {len(m)} replies ({sum(a[0] == b[0] for a, b in zip(m, ref))} same length)  "
          f"{sum(x[0] for x in m) / sum(x[1] for x in m) * 1e3:6.1f} tok/s  median {st.median(big):5.2f} ms/round  "
          f"prompt {sum(x[0] for x in rd) / sum(x[1] for x in rd) * 1e3:5.0f} tok/s  total {sum(x['s'] for x in r):4.0f} s  "
          f"slots {re.findall(r'-> ([0-9]+) slots', t)[-1:]}  pauses {len(pa)}, {sum(pa) / 1e3:.1f} s")
