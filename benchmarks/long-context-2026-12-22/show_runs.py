#!/usr/bin/env python3
"""Round-time breakdown of results.jsonl rows, flagging runs whose CPU expert pool was slowed.

Usage: show_runs.py [LABEL_PREFIX ...]     (no prefix = every row)
Rows older than the pool_gbs field get it from raw/<label>.txt. Medians per config use clean runs only.
"""
import json
import re
import statistics
import sys
from pathlib import Path

import host_state

HERE = Path(__file__).resolve().parent
prefixes = tuple(sys.argv[1:]) or ("",)
groups: dict[str, list] = {}
print(f"{'label':28s} {'tok/s':>6} {'t/rd':>5} {'round':>6} {'rings':>6} {'pool':>6} {'mtp':>5} {'GB/s':>5} {'other':>5}")
for line in (HERE / "results.jsonl").read_text().splitlines():
    if not line.strip():
        continue
    r = json.loads(line)
    if not r["label"].startswith(prefixes) or not r.get("decode_tps"):
        continue
    gbs = r.get("pool_gbs")
    raw = HERE / "raw" / f"{r['label']}.txt"
    if gbs is None and raw.exists():
        gbs = host_state.pool_gbs(raw.read_text())
    slow = host_state.cpu_slowed(r["quant"], gbs)
    rnd = 1000 * r.get("tok_per_round", 0) / r["decode_tps"]
    print(f"{r['label']:28s} {r['decode_tps']:6.1f} {r.get('tok_per_round', 0):5.2f} {rnd:6.1f} {r.get('rings_ms', 0):6.1f} "
          f"{r.get('pool_ms', 0):6.1f} {r.get('mtp_ms', 0):5.1f} {gbs or 0:5.1f} "
          f"{r.get('host', {}).get('other_cores_tail', '-'):>5}{'  CPU-SLOWED' if slow else ''}")
    groups.setdefault(re.sub(r"_?r\d+(_x\d+)?$", "", r["label"]), []).append((r["decode_tps"], slow))
print("\nmedians over clean runs (configs with repeats)")
for g, v in groups.items():
    if len(v) < 2:
        continue
    clean = [t for t, slow in v if slow is False]
    med = f"{statistics.median(clean):6.1f}  ({min(clean):.1f}-{max(clean):.1f})" if clean else "   n/a"
    print(f"{g:28s} {med}  n={len(clean)} clean of {len(v)}")
