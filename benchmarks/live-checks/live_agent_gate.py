#!/usr/bin/env python3
"""Run agent_eval's exact 20 greedy coding tasks directly against 127.0.0.1:8090."""
import json, sys, time, urllib.error, urllib.request
from pathlib import Path
sys.path.insert(0, "/home/tonym/Projects/strata/benchmarks/long-context-2026-12-22")
import agent_eval as ae

label = sys.argv[1]
n_tasks = int(sys.argv[2]) if len(sys.argv) > 2 else 20
cfg = json.loads(Path("/home/tonym/Projects/strata/docker/strata-qwen4/data/run/config.json").read_text())
key = cfg.get("api_key", cfg.get("apiKey", ""))
model = cfg.get("model_name", "qwen4-35b-a3b")

def chat(msgs):
    body = {
        "model": model,
        "temperature": 0,
        "max_tokens": 4096,
        "messages": msgs,
        "tools": ae.TOOLS,
        "chat_template_kwargs": {"enable_thinking": True},
    }
    req = urllib.request.Request(
        "http://127.0.0.1:8090/v1/chat/completions",
        json.dumps(body).encode(),
        {"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
    )
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())

tasks = ae.make_tasks(n_tasks)
rows = []
t0 = time.time()
for i, t in enumerate(tasks):
    msgs = [
        {"role": "system", "content": "You are a careful coding agent. Work only through the tools."},
        {"role": "user", "content": "Some functions in this Python project are broken and their tests fail. Find and fix every "
         "bug in the source files with small edits, then run the tests to confirm. Do not rewrite working code. "
         "Say DONE when all tests pass."},
    ]
    r = {"turns": 0, "tokens": 0, "calls": 0, "errors": {}, "end": "turn_limit"}
    ts = time.time()
    for _ in range(ae.MAX_TURNS):
        try:
            d = chat(msgs)
        except urllib.error.HTTPError as e:
            r["end"] = f"http {e.code}"
            break
        c, m = d["choices"][0], d["choices"][0]["message"]
        r["turns"] += 1
        r["tokens"] += d["usage"]["completion_tokens"]
        if c["finish_reason"] == "length":
            r["errors"]["cut_off"] = r["errors"].get("cut_off", 0) + 1
        calls = m.get("tool_calls") or []
        msgs.append({k: v for k, v in m.items() if v is not None})
        if not calls:
            r["end"] = "stopped"
            break
        for tc in calls:
            r["calls"] += 1
            try:
                res, err = ae.call_tool(t, tc["function"]["name"], json.loads(tc["function"]["arguments"] or "{}"))
            except (ValueError, AttributeError, TypeError):
                res, err = "error: arguments are not a valid JSON object", "bad_json"
            if err:
                r["errors"][err] = r["errors"].get(err, 0) + 1
            msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": res})
    left = ae.run_tests(t)
    r.update(fixed=sum(b not in left for b in t["bugs"]), broke=sum(f not in t["bugs"] for f in left),
             s=round(time.time() - ts, 1), solved=not left)
    rows.append(r)

dt = time.time() - t0
errs = {}
for r in rows:
    for k, x in r["errors"].items():
        errs[k] = errs.get(k, 0) + x
print(f"{label}: solved {sum(r['solved'] for r in rows)}/{n_tasks}, fixed {sum(r['fixed'] for r in rows)}/{3*n_tasks}, "
      f"broke {sum(r['broke'] for r in rows)}, turns {sum(r['turns'] for r in rows)}, "
      f"tokens {sum(r['tokens'] for r in rows)}, calls {sum(r['calls'] for r in rows)}, "
      f"errors {errs}, time {dt:.1f}s ({dt/n_tasks:.1f}s/task)", flush=True)
