#!/usr/bin/env python3
"""Quick view of the F_ (dispatch-flag A/B) rows in results.jsonl."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
for line in (HERE / "results.jsonl").read_text().splitlines():
    if not line.strip():
        continue
    r = json.loads(line)
    if not r["label"].startswith("F_"):
        continue
    print(f"{r['label']:24s} rc={r['rc']} decode={r.get('decode_tps', 0):6.1f} "
          f"acc={r.get('accept', 0):.2f} tok/rd={r.get('tok_per_round', 0):.2f} "
          f"rings={r.get('rings_ms', 0):5.2f} prefill={r.get('prefill_tps', 0):6.0f} wall={r.get('wall_s', 0):5.0f}s")
