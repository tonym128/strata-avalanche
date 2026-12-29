#!/usr/bin/env python3
"""drafter_eval.py run QUANT+SETTING | report REF: writing speed by kind of text (the GPU must be free: run_clean.py).

Two prompts a kind, greedy, up to 700 tokens. A drafter is judged by ms a token, so a different text costs little; the mean over
kinds weighs every kind the same. -> drafter_eval/SETTING.jsonl
"""
import json
import math
import re
import sys
import time
import urllib.request

import code_eval as ce

OUT = ce.rm.HERE / "drafter_eval"
SRC = (ce.rm.HERE / "code_eval.py").read_text()[:9000]
DOC = (ce.rm.HERE.parents[1] / "AGENT.md").read_text()[:14000]
KINDS = {
    "chat": ["Explain how TCP congestion control works, in about 500 words.", "I have two weeks in Japan in spring with a teenager who loves trains. Suggest a day by day plan."],
    "code": ["Write a Python class for an LRU cache with time to live, type hints and pytest tests.", "Write a TypeScript function that parses a CSV string with quoted fields, and unit tests for it."],
    "edit": ["Rewrite this file with a docstring on every function and nothing else changed. Reply with the code only.\n\n```python\n" + SRC + "\n```",
             "In this code rename `setting` to `profile` everywhere and show the whole changed file.\n\n```python\n" + SRC + "\n```"],
    "think": ["A train leaves at 9:40 and travels 212 km at 84 km/h, waits 17 minutes, then travels 96 km at 60 km/h. When does it arrive?", "How many positive integers below 1000 are divisible by 6 or 15 but not by 4?"],
    "json": ["Give 12 fictional employees as a JSON array with id, name, email, department, salary, start_date and skills.", "Write an OpenAPI 3 YAML file for a small library service with books, members and loans."],
    "digest": ["Summarise these notes for a new team member in about 400 words.\n\n" + DOC, "List every decision in these notes as a table with its reason.\n\n" + DOC],
    "story": ["Write a short story about a lighthouse keeper who finds a letter addressed to himself, in about 500 words.", "Schreibe einen Brief an einen Freund ueber einen verregneten Urlaub an der Nordsee, etwa 400 Woerter."],
}


def ask(key: str, text: str, n: int, think: bool) -> None:
    b = {"model": "eval", "temperature": 0, "max_tokens": n, "messages": [{"role": "user", "content": text}], "chat_template_kwargs": {"enable_thinking": think}}
    r = urllib.request.Request(f"http://127.0.0.1:{ce.PORT}/v1/chat/completions", json.dumps(b).encode(),
                               {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    urllib.request.urlopen(r, timeout=300).read()


def run(q: str) -> None:
    OUT.mkdir(exist_ok=True)
    ce.OUT.mkdir(exist_ok=True)
    srv, key = ce.start(q)
    log, out = ce.OUT / f"{q}.engine.log", {}
    try:
        ce.wait_ready(srv, q)
        ask(key, "hi", 300, False)
        t = log.read_text(errors="replace")
        df = "+v42d" in q or "+v42t" in q
        if df != ("DFlash2 drafter on" in t) or df == ("strata mtp: draft layer loaded" in t):
            raise SystemExit(f"{q}: the wrong drafter is loaded")
        for k, ps in KINDS.items():
            pos = log.stat().st_size
            for p in ps:
                ask(key, p, 700, k == "think")
            time.sleep(0.5)
            with log.open("rb") as f:
                f.seek(pos)
                t = f.read().decode(errors="replace")
            g = [tuple(map(int, x)) for x in re.findall(r"tok/s\), (\d+) generated in (\d+) ms .*?drafts accepted (\d+) of (\d+)", t)]
            n, ms, a, d = map(sum, zip(*g))
            out[k] = {"tokens": n, "ms": ms, "tok_s": round(n / ms * 1e3, 1), "per_round": round(n / (n - a), 2), "accepted": round(a / max(1, d), 3), "ms_round": round(ms / (n - a), 2)}
    finally:
        ce.stop(srv, q)
    (OUT / f"{q}.jsonl").write_text(json.dumps(out) + "\n")
    print(q, {k: v["tok_s"] for k, v in out.items()}, flush=True)


def report(ref: str) -> None:
    r = json.loads((OUT / f"{ref}.jsonl").read_text())
    print(f"{'':16}" + "".join(f"{k:>9}" for k in KINDS) + "   mean gain   (tok/s; then tokens a round, ms a round)")
    for p in sorted(OUT.glob("*.jsonl")):
        d = json.loads(p.read_text())
        g = math.exp(sum(math.log(d[k]["tok_s"] / r[k]["tok_s"]) for k in KINDS) / len(KINDS)) - 1
        print(f"{p.stem:16}" + "".join(f"{d[k]['tok_s']:9.1f}" for k in KINDS) + f"   {g:+.1%}")
        print(f"{'':16}" + "".join(f"{d[k]['per_round']:9.2f}" for k in KINDS))
        print(f"{'':16}" + "".join(f"{d[k]['ms_round']:9.2f}" for k in KINDS))


if __name__ == "__main__":
    {"run": run, "report": report}[sys.argv[1]](sys.argv[2])
