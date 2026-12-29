#!/usr/bin/env python3
"""Decode speed at ~100k tokens over varied replies: 3 texts x 6 tasks, through the real server.

Usage: long_eval.py run QUANT[+setting] | report REF     (through `run_clean.py long`)
Greedy, max 700 tokens. The tasks on one text share its cached prompt. Quality is not scored: see recall_eval, agent_eval.
"""
import glob
import json
import random
import re
import sys
import time
import urllib.request

import code_eval as ce
import run_matrix as rm

OUT = rm.HERE / "long_eval"
AV = "/home/tonym/Projects/avalanche"
CHARS = {"cpp": 330_000, "python": 400_000, "prose": 330_000}
FILES = {"cpp": [f"{AV}/src/engine/src/core/*.cpp"], "python": [f"{AV}/src/terminal/serve/**/*.py"],
         "prose": [f"{AV}/baselines/*.md", f"{AV}/src/**/*.md"]}
TASKS = [("explain", "Explain the main responsibilities of the material above to a new team member.", False),
         ("review", "Pick one function or section above and review it critically, quoting the parts you discuss.", False),
         ("write", "Write a new Python module with tests that implements a small part of what is described above.", False),
         ("edit", "Quote one passage of about 40 lines from above exactly, then give an improved version of it in full.", False),
         ("list", "List 15 specific names defined or mentioned above, each with a one-sentence description, as a table.", False),
         ("think", "What is the most likely source of bugs in the material above? Reason about it first.", True)]


def text(kind: str) -> str:
    files = sorted({f for g in FILES[kind] for f in glob.glob(g, recursive=True)})
    random.Random(7).shuffle(files)
    out = ""
    for f in files:
        out += f"\n===== {f.split('/')[-1]} =====\n" + open(f, errors="replace").read()[:60_000]
        if len(out) >= CHARS[kind]:
            break
    return out[:CHARS[kind]]


def run(q: str) -> None:
    OUT.mkdir(exist_ok=True)
    srv, key = ce.start(q)
    rows = []
    try:
        ce.wait_ready(srv, q)
        for kind in FILES:
            doc = text(kind)
            for name, task, think in TASKS:
                body = {"model": "eval", "temperature": 0, "max_tokens": 700, "chat_template_kwargs": {"enable_thinking": think},
                        "messages": [{"role": "user", "content": doc + "\n\n" + task}]}
                req = urllib.request.Request(f"http://127.0.0.1:{ce.PORT}/v1/chat/completions", json.dumps(body).encode(),
                                             {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
                t0 = time.time()
                d = json.load(urllib.request.urlopen(req, timeout=900))
                rows.append({"text": kind, "task": name, "prompt": d["usage"]["prompt_tokens"], "tokens": d["usage"]["completion_tokens"],
                             "s": round(time.time() - t0, 1), "reply": d["choices"][0]["message"]})
                print(q, kind, name, rows[-1]["prompt"], rows[-1]["tokens"], flush=True)
        time.sleep(1)
    finally:
        ce.stop(srv, q)
    log = (ce.OUT / f"{q}.engine.log").read_text(errors="replace")
    m = re.findall(r"tok/s\), (\d+) generated in (\d+) ms .*?drafts accepted (\d+) of", log)
    if len(m) != len(rows):
        sys.exit(f"{len(m)} engine reports for {len(rows)} replies")
    for r, (n, ms, acc) in zip(rows, m):
        r.update(gen=int(n), ms=int(ms), rounds=int(n) - int(acc))
    (OUT / f"{q}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


def report(ref: str) -> None:
    R = {p.stem: {(r["text"], r["task"]): r for r in map(json.loads, p.open())} for p in sorted(OUT.glob("*.jsonl"))}
    tps = lambda rs: sum(r["gen"] for r in rs) / sum(r["ms"] for r in rs) * 1e3
    print(f"{'':16}" + "".join(f"{q:>16}" for q in R))
    for k in R[ref]:
        print(f"{k[0]:7}{k[1]:9}" + "".join(f"{tps([R[q][k]]):16.1f}" for q in R))
    for q, v in R.items():
        rs, rng, b = list(v.values()), random.Random(1), []
        for _ in range(4000):
            ks = rng.choices(list(v), k=len(v))
            b.append(tps([v[k] for k in ks]) / tps([R[ref][k] for k in ks]))
        b.sort()
        print(f"{q:16} {tps(rs):6.1f} tok/s  {sum(r['gen'] for r in rs) / sum(r['rounds'] for r in rs):.2f} tok/round  "
              f"{sum(r['ms'] for r in rs) / sum(r['rounds'] for r in rs):.2f} ms/round  against {ref}: x{tps(rs) / tps(R[ref].values()):.3f} "
              f"(95% {b[100]:.3f}-{b[-101]:.3f}), faster on {sum(tps([v[k]]) > tps([R[ref][k]]) for k in v)}/{len(v)}")


if __name__ == "__main__":
    a = sys.argv[1:]
    run(a[1]) if a[:1] == ["run"] and len(a) == 2 else report(a[1]) if a[:1] == ["report"] and len(a) == 2 else sys.exit(__doc__)
