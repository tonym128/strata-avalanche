#!/usr/bin/env python3
"""live_eval.py LABEL [TASKS]: speed and coding tasks on the live container (port 8090), as a user meets it.

8 fixed replies twice, one 14k and one 105k document with hidden facts, then agent_eval's tasks. Timings are the engine's own
(data/run/engine.log). The API key is read from the deployment's .env and never printed. -> live_eval/LABEL.json
"""
import json
import re
import statistics as st
import sys
import time
import urllib.request
from pathlib import Path

import agent_eval as ae
import code_eval as ce
import recall_eval as R

ENV = Path("/home/tonym/Projects/strata-avalanche/.env")
LOG = ce.rm.HERE.parents[1] / "docker/strata-qwen4/data/run/engine.log"
KEY = re.search(r'^API_KEY=["\']?([^"\'\n]+)', ENV.read_text(), re.M).group(1)
ce.PORT = 8090
PROMPTS = ["Write a Python class for an LRU cache with tests.", "Explain how TCP congestion control works, in about 500 words.",
           "Write a bash script that backs up a folder with rotation and logging.", "Compare Rust and Go for a network service."]


def ask(text: str, n: int) -> str:
    b = {"model": "eval", "temperature": 0, "max_tokens": n, "messages": [{"role": "user", "content": text}],
         "chat_template_kwargs": {"enable_thinking": False}}
    r = urllib.request.Request("http://127.0.0.1:8090/v1/chat/completions", json.dumps(b).encode(),
                               {"Content-Type": "application/json", "Authorization": f"Bearer {KEY}"})
    return json.load(urllib.request.urlopen(r, timeout=600))["choices"][0]["message"]["content"]


def since(pos: int) -> dict:
    time.sleep(1)
    with LOG.open("rb") as f:
        f.seek(pos)
        t = f.read().decode(errors="replace")
    g = [tuple(map(int, x)) for x in re.findall(r"tok/s\), (\d+) generated in (\d+) ms .*?drafts accepted (\d+) of", t)]
    p = [tuple(map(int, x)) for x in re.findall(r"\+ (\d+) read in (\d+) ms", t)]
    z = [int(x) for x in re.findall(r"paused the GPU for (\d+) ms", t)]
    return {"replies": len(g), "tok_s": round(sum(x[0] for x in g) / sum(x[1] for x in g) * 1e3, 1),
            "ms_round": round(st.median(x[1] / max(1, x[0] - x[2]) for x in g if x[0] >= 100 or len(g) < 4), 2),
            "read_tok_s": round(sum(x[0] for x in p) / sum(x[1] for x in p) * 1e3), "read_tokens": sum(x[0] for x in p),
            "read_s": round(sum(x[1] for x in p) / 1e3, 1), "write_s": round(sum(x[1] for x in g) / 1e3, 1), "pauses": len(z), "pause_s": sum(z) / 1e3}


if __name__ == "__main__":
    label, n = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 10
    out = {"load_s": 0}
    t0 = time.time(); ask("hi", 5); out["load_s"] = round(time.time() - t0, 1)
    pos = LOG.stat().st_size
    for _ in range(2):
        for p in PROMPTS:
            ask(p, 900)
    out["replies"] = since(pos)
    for name, k, cut in (("doc14k", 0, 45000), ("doc105k", 1, None)):
        doc, facts = R.document(k)
        doc = doc[:cut]
        want = {a: b for a, b in facts.items() if b in doc}
        pos = LOG.stat().st_size
        a = ask(doc + "\n\nComments in the code above give access codes for stations. List the code for each of these stations, one `name: code` per line: "
                + ", ".join(want), 900)
        out[name] = {**since(pos), "facts": f"{sum(v in a for v in want.values())}/{len(want)}"}
    pos = LOG.stat().st_size
    t0 = time.time()
    rows = [ae.solve(KEY, t) for t in ae.make_tasks(n)]
    out["agent"] = {**since(pos), "solved": f"{sum(r['solved'] for r in rows)}/{n}", "total_s": round(sum(r["s"] for r in rows), 1), "tokens": sum(r["tokens"] for r in rows)}
    (ce.rm.HERE / "live_eval").mkdir(exist_ok=True)
    (ce.rm.HERE / f"live_eval/{label}.json").write_text(json.dumps(out, indent=1))
    for k, v in out.items():
        print(f"{label:10} {k:8} {v}", flush=True)
