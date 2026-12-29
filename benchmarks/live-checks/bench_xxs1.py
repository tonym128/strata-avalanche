#!/usr/bin/env python3
"""Host ABBA benchmark for strata-xxs1 (IQ3_XXS WMMA hybrid kernel) using code_eval.start/stop."""
import hashlib, json, os, re, subprocess, sys, time, urllib.request
sys.path.insert(0, "/home/tonym/Projects/strata/benchmarks/long-context-2026-12-22")
import code_eval as ce

BIN = "/home/tonym/Projects/strata/build-42/bin/strata-xxs1"
PROMPTS = [
    "Write a Python class for an LRU cache with tests.",
    "Explain how TCP congestion control works, in about 500 words.",
    "Write a bash script that backs up a folder with rotation, and explain it.",
    "Refactor this into async code and explain: def f(urls):\n    return [requests.get(u).text for u in urls]",
]

def run_one(label, extra_env):
    sname = f"v42d_xxs_{label}"
    base_cfg = ce.SETTINGS["v42dpsa2"]
    ce.SETTINGS[sname] = {**base_cfg, "bin": BIN, "env": {**base_cfg["env"], **extra_env}}
    q = f"I2M+{sname}"
    srv, key = ce.start(q)
    log_path = ce.OUT / f"{q}.engine.log"
    try:
        ce.wait_ready(srv, q)
        def ask(prompt, max_tok=900):
            body = {"model": "eval", "temperature": 0, "max_tokens": max_tok,
                    "messages": [{"role": "user", "content": prompt}],
                    "chat_template_kwargs": {"enable_thinking": False}}
            req = urllib.request.Request(f"http://127.0.0.1:{ce.PORT}/v1/chat/completions",
                                         json.dumps(body).encode(),
                                         {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.loads(r.read())
        ask("hi", 20)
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
        toks = sum(a for a, _ in g)
        ms = sum(b for _, b in g)
        print(f"{label:18s} replies {len(g)} tokens {toks} ms {ms} tok/s {toks/ms*1e3:.1f} text {h.hexdigest()[:12]}", flush=True)
    finally:
        ce.stop(srv, q)

subprocess.run(["powerprofilesctl", "set", "performance"], check=False)
subprocess.run(["docker", "stop", "strata-avalanche-strata-1"], check=True, stdout=subprocess.DEVNULL)
try:
    time.sleep(3)
    cases = [
        ("base_start",       {}),
        ("moeh_hc_gp",       {"STRATA_R9700_Q4_MOE_HYBRID": "1", "STRATA_HC_PERSIST": "1", "STRATA_GRAPH_PRIO": "1"}),
        ("xxs_only",         {"STRATA_R9700_Q4_MOE_HYBRID_XXS": "1"}),
        ("xxs_moeh_1",       {"STRATA_R9700_Q4_MOE_HYBRID": "1", "STRATA_R9700_Q4_MOE_HYBRID_XXS": "1"}),
        ("xxs_moeh_2",       {"STRATA_R9700_Q4_MOE_HYBRID": "1", "STRATA_R9700_Q4_MOE_HYBRID_XXS": "1"}),
        ("xxs_moeh_hc_gp",   {"STRATA_R9700_Q4_MOE_HYBRID": "1", "STRATA_R9700_Q4_MOE_HYBRID_XXS": "1", "STRATA_HC_PERSIST": "1", "STRATA_GRAPH_PRIO": "1"}),
        ("base_end",         {}),
    ]
    for name, env in cases:
        try:
            run_one(name, env)
        except Exception as e:
            print(f"{name:18s} ERROR: {e}", flush=True)
finally:
    subprocess.run(["docker", "start", "strata-avalanche-strata-1"], check=False, stdout=subprocess.DEVNULL)
    subprocess.run(["powerprofilesctl", "set", "power-saver"], check=False)
    print("=== BENCH XXS1 DONE ===", flush=True)
