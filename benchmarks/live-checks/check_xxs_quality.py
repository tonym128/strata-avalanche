#!/usr/bin/env python3
"""Verify xxs_only output quality and run ABBA speed check + 20-task coding gate."""
import hashlib, json, os, re, subprocess, sys, time, urllib.request
sys.path.insert(0, "/home/tonym/Projects/strata/benchmarks/long-context-2026-12-22")
import code_eval as ce
import agent_eval as ae

BIN = "/home/tonym/Projects/strata/build-42/bin/strata-xxs1"
PROMPTS = [
    "Write a Python class for an LRU cache with tests.",
    "Explain how TCP congestion control works, in about 500 words.",
    "Write a bash script that backs up a folder with rotation, and explain it.",
    "Refactor this into async code and explain: def f(urls):\n    return [requests.get(u).text for u in urls]",
]

def run_check(label, extra_env, show_sample=False, run_agent=False):
    sname = f"v42d_q_{label}"
    base_cfg = ce.SETTINGS["v42dpsa2"]
    ce.SETTINGS[sname] = {**base_cfg, "bin": BIN, "env": {**base_cfg["env"], **extra_env}}
    q = f"I2M+{sname}"
    srv, key = ce.start(q)
    log_path = ce.OUT / f"{q}.engine.log"
    try:
        ce.wait_ready(srv, q)
        def ask(prompt, max_tok=900, think=False, tools=None):
            body = {"model": "eval", "temperature": 0, "max_tokens": max_tok,
                    "messages": prompt if isinstance(prompt, list) else [{"role": "user", "content": prompt}],
                    "chat_template_kwargs": {"enable_thinking": think}}
            if tools: body["tools"] = tools
            req = urllib.request.Request(f"http://127.0.0.1:{ce.PORT}/v1/chat/completions",
                                         json.dumps(body).encode(),
                                         {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.loads(r.read())
        ask("hi", 20)
        if show_sample:
            d = ask("Explain in 3 concise sentences what TCP slow start does.", 200)
            print(f"--- SAMPLE ({label}) ---")
            print(d["choices"][0]["message"]["content"])
            print("--- END SAMPLE ---", flush=True)
        start_pos = log_path.stat().st_size
        h = hashlib.sha256()
        for _ in range(2):
            for pr in PROMPTS:
                d = ask(pr, 900)
                h.update(d["choices"][0]["message"]["content"].encode())
        time.sleep(0.5)
        with log_path.open("rb") as f:
            f.seek(start_pos)
            txt = f.read().decode("utf-8", "replace")
        g = [(int(a), int(b)) for a, b in re.findall(r"tok/s\), (\d+) generated in (\d+) ms", txt)]
        toks = sum(a for a, _ in g); ms = sum(b for _, b in g)
        print(f"AB  {label:12s} tokens {toks} ms {ms} tok/s {toks/ms*1e3:.1f} text {h.hexdigest()[:12]}", flush=True)

        if run_agent:
            tasks = ae.make_tasks(20)
            rows = []
            t0 = time.time()
            for t in tasks:
                msgs = [
                    {"role": "system", "content": "You are a careful coding agent. Work only through the tools."},
                    {"role": "user", "content": "Some functions in this Python project are broken and their tests fail. Find and fix every bug in the source files with small edits, then run the tests to confirm. Do not rewrite working code. Say DONE when all tests pass."},
                ]
                r = {"turns": 0, "tokens": 0, "calls": 0, "errors": {}}
                for _ in range(ae.MAX_TURNS):
                    d = ask(msgs, 4096, think=True, tools=ae.TOOLS)
                    c, m = d["choices"][0], d["choices"][0]["message"]
                    r["turns"] += 1; r["tokens"] += d["usage"]["completion_tokens"]
                    calls = m.get("tool_calls") or []
                    msgs.append({k: v for k, v in m.items() if v is not None})
                    if not calls: break
                    for tc in calls:
                        r["calls"] += 1
                        try:
                            res, err = ae.call_tool(t, tc["function"]["name"], json.loads(tc["function"]["arguments"] or "{}"))
                        except Exception:
                            res, err = "error: bad json", "bad_json"
                        if err: r["errors"][err] = r["errors"].get(err, 0) + 1
                        msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": res})
                left = ae.run_tests(t)
                r.update(fixed=sum(b not in left for b in t["bugs"]), broke=sum(f not in t["bugs"] for f in left), solved=not left)
                rows.append(r)
            dt = time.time() - t0
            errs = {}
            for r in rows:
                for k, x in r["errors"].items(): errs[k] = errs.get(k, 0) + x
            print(f"AGT {label:12s} solved {sum(r['solved'] for r in rows)}/20 fixed {sum(r['fixed'] for r in rows)}/60 broke {sum(r['broke'] for r in rows)} turns {sum(r['turns'] for r in rows)} tokens {sum(r['tokens'] for r in rows)} errors {errs} time {dt:.1f}s", flush=True)
    finally:
        ce.stop(srv, q)

subprocess.run(["powerprofilesctl", "set", "performance"], check=False)
subprocess.run(["docker", "stop", "strata-avalanche-strata-1"], check=True, stdout=subprocess.DEVNULL)
try:
    time.sleep(3)
    run_check("base_1",   {}, show_sample=True, run_agent=False)
    run_check("xxs_1",    {"STRATA_R9700_Q4_MOE_HYBRID_XXS": "1"}, show_sample=True, run_agent=True)
    run_check("xxs_2",    {"STRATA_R9700_Q4_MOE_HYBRID_XXS": "1"}, show_sample=False, run_agent=False)
    run_check("base_2",   {}, show_sample=False, run_agent=True)
finally:
    subprocess.run(["docker", "start", "strata-avalanche-strata-1"], check=False, stdout=subprocess.DEVNULL)
    subprocess.run(["powerprofilesctl", "set", "power-saver"], check=False)
    print("=== QUALITY CHECK DONE ===", flush=True)
