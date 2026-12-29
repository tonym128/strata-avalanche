#!/usr/bin/env python3
"""dump.py GEN.jsonl DUMPS: the engine reads each prompt+reply once and records the drafter's inputs (STRATA_R9700_TEACHER_DUMP). The GPU must be free.
Resumable by id. -> DUMPS/<id>.tbin and DUMPS/order.jsonl"""
import json, os, sys, time, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); import code_eval as ce
gen, out = [json.loads(l) for l in open(sys.argv[1])], Path(sys.argv[2]); out.mkdir(exist_ok=True); raw = out / "raw"; raw.mkdir(exist_ok=True)
for f in raw.glob("*.tbin"): f.unlink()   # files of a stopped run
order = out / "order.jsonl"; done = {json.loads(l)["id"] for l in order.read_text().splitlines()} if order.exists() else set()
s = ce.SETTINGS["v42df6p50"]; ce.SETTINGS["v42dump"] = {**s, "env": {**s["env"], "STRATA_R9700_TEACHER_DUMP": str(raw)}}
srv, key = ce.start("I2M+v42dump"); t0 = time.time(); n = 0
def ask(t):
    r = urllib.request.Request(f"http://127.0.0.1:{ce.PORT}/v1/completions", json.dumps({"model": "eval", "prompt": t, "max_tokens": 1, "temperature": 0}).encode(), {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    return json.load(urllib.request.urlopen(r, timeout=300))["usage"]["prompt_tokens"]
try:
    ce.wait_ready(srv, "I2M+v42dump"); ask("hello"); time.sleep(1)
    prev = None
    def settle():   # a file is complete once the next request opened its own
        global n
        fs = sorted(raw.glob("*.tbin"), key=lambda p: p.stat().st_mtime_ns)
        for f in fs[:-1]:
            if f.name in names:
                g, start = names.pop(f.name); os.replace(f, out / f"{g['id']}.tbin"); n += 1
                with order.open("a") as h: h.write(json.dumps({"id": g["id"], "file": f"{g['id']}.tbin", "kind": g["kind"], "start": start}) + "\n")
            else: f.unlink()
    names = {}
    for g in gen:
        if g["id"] in done or g["n"] < 60: continue
        before = {p.name for p in raw.glob("*.tbin")}; ask(g["prompt"] + g["text"]); new = {p.name for p in raw.glob("*.tbin")} - before
        if len(new) == 1: names[new.pop()] = (g, g["n_prompt"])
        settle()
    ask("bye"); time.sleep(1); settle()
finally: ce.stop(srv, "I2M+v42dump")
print("recorded", n, "in", round(time.time() - t0), "s")
