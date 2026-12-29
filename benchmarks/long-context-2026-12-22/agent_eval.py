#!/usr/bin/env python3
"""Agent-style quality test: find and fix 3 planted bugs in a small project, through tool calls.

Usage: agent_eval.py run QUANT [N]   (GPU must be free: run through `run_clean.py agent`)
       agent_eval.py report | selftest
Each task: 5 modules of 12 functions (HumanEval reference solutions), 3 of them mutated so their tests fail, and four
tools: list_files, read_file, edit_file, run_tests. Greedy, thinking on, at most MAX_TURNS replies. Tasks are generated
from a fixed seed, so every model gets the same ones. Counts bugs fixed, new breakage, and malformed or failed calls.
"""
import ast
import json
import os
import random
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request

import code_eval as ce
import run_matrix as rm

OUT = rm.HERE / "agent_eval"
MAX_TURNS, N_TASKS = 24, 20
N_RUN = int(os.environ.get("AGENT_TASKS", N_TASKS))  # fewer for speed-only comparisons on the same first tasks
TOOLS = [{"type": "function", "function": {"name": n, "description": d, "parameters": {
    "type": "object", "properties": {k: {"type": "string", "description": v} for k, v in ps.items()}, "required": list(ps)}}}
    for n, d, ps in (
        ("list_files", "List the project's files.", {}),
        ("read_file", "Return the text of one file.", {"path": "file name, e.g. mod_a.py"}),
        ("edit_file", "Replace old_text, which must occur exactly once in the file, by new_text.",
         {"path": "file name", "old_text": "exact text to replace, with its indentation", "new_text": "replacement"}),
        ("run_tests", "Run the whole test suite and list the failing functions.", {}))]
RUNNER = r'''
import json, subprocess, sys
for j in json.load(sys.stdin):
    try:
        r = subprocess.run([sys.executable, "-I", "-c", j["src"]], capture_output=True, text=True, timeout=5, cwd="/tmp")
        err = "" if r.returncode == 0 else (r.stderr.strip().splitlines() or ["failed"])[-1][:200]
    except subprocess.TimeoutExpired:
        err = "timed out"
    print(json.dumps({"id": j["id"], "err": err}), flush=True)
'''
SWAP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.Add: ast.Sub,
        ast.Sub: ast.Add, ast.And: ast.Or, ast.Or: ast.And}


def sandbox(jobs: list[dict]) -> dict[str, str]:
    """id -> error text ('' = passed)."""
    r = subprocess.run(["docker", "run", "--rm", "-i", "--network", "none", "--read-only", "--tmpfs", "/tmp", "--user",
                        "65534:65534", "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--memory", "1g",
                        "--pids-limit", "64", "--cpus", "2", "--entrypoint", "python3", "strata-avalanche:local", "-c", RUNNER],
                       input=json.dumps(jobs), capture_output=True, text=True, timeout=600)
    out = {j["id"]: j["err"] for j in map(json.loads, r.stdout.splitlines())}
    assert len(out) == len(jobs), r.stderr[-400:]
    return out


def mutants(src: str) -> list[str]:
    """Every version of `src` with one operator flipped or one small integer off by one."""
    out, n = [], len([1 for _ in ast.walk(ast.parse(src))])
    for i in range(n):
        tree = ast.parse(src)
        node = list(ast.walk(tree))[i]
        if isinstance(node, ast.Compare) and type(node.ops[0]) in SWAP:
            node.ops[0] = SWAP[type(node.ops[0])]()
        elif isinstance(node, (ast.BinOp, ast.BoolOp)) and type(node.op) in SWAP:
            node.op = SWAP[type(node.op)]()
        elif isinstance(node, ast.Constant) and type(node.value) is int and 0 <= node.value <= 10:
            node.value += 1
        else:
            continue
        out.append(ast.unparse(tree))
    return out


def make_tasks(n: int) -> list[dict]:
    """n projects; cached, since checking the mutants takes a minute."""
    cache = OUT / "tasks.json"
    if cache.exists():
        return json.loads(cache.read_text())[:n]
    OUT.mkdir(exist_ok=True)
    rng = random.Random(20261225)
    funcs = {}
    for p in ce.PROBLEMS:
        src = ast.unparse(ast.parse(p["prompt"] + p["canonical_solution"]))
        if p["prompt"].count("\ndef ") + p["prompt"].startswith("def ") == 1 and "import" not in src.replace("from typing import", ""):
            funcs[p["entry_point"]] = (src, p["test"])

    def some(ms: list[str]) -> list[str]:
        return rng.sample(ms, min(6, len(ms)))

    jobs = [{"id": f"{f}|{i}", "src": m + "\n" + t + f"\ncheck({f})\n"}
            for f, (s, t) in funcs.items() for i, m in enumerate(some(mutants(s)))]
    keep = {j["id"]: j["src"].split("\n" + funcs[j["id"].split("|")[0]][1])[0] for j in jobs}
    res = sandbox(jobs)
    ok = sandbox([{"id": f, "src": s + "\n" + t + f"\ncheck({f})\n"} for f, (s, t) in funcs.items()])
    good = [f for f in funcs if ok[f] == ""]
    bad: dict[str, list[str]] = {}
    for k, err in res.items():
        if err and err != "timed out" and k.split("|")[0] in good:
            bad.setdefault(k.split("|")[0], []).append(keep[k])
    tasks = []
    for _ in range(N_TASKS):
        names = rng.sample(good, 60)
        bugs = rng.sample([x for x in names if x in bad], 3)
        files = {}
        for m in range(5):
            body = [rng.choice(bad[f]) if f in bugs else funcs[f][0] for f in names[m * 12:m * 12 + 12]]
            files[f"mod_{'abcde'[m]}.py"] = "\n\n\n".join(body) + "\n"
        tasks.append({"files": files, "bugs": bugs, "names": names})
    cache.write_text(json.dumps(tasks))
    return tasks[:n]


TESTS = {p["entry_point"]: p["test"] for p in ce.PROBLEMS}


def run_tests(t: dict) -> dict[str, str]:
    return {k: v for k, v in sandbox([
        {"id": f, "src": t["files"][f"mod_{'abcde'[i // 12]}.py"] + "\n" + TESTS[f] + f"\ncheck({f})\n"}
        for i, f in enumerate(t["names"])]).items() if v}


def call_tool(t: dict, name: str, a: dict) -> tuple[str, str | None]:
    """(result text, error kind)."""
    if name == "list_files":
        return "\n".join(t["files"]), None
    if name == "run_tests":
        f = run_tests(t)
        return "All 60 tests pass." if not f else f"{len(f)} of 60 failing:\n" + "\n".join(f"{k}: {v}" for k, v in f.items()), None
    if name not in ("read_file", "edit_file"):
        return f"error: no tool named {name}", "unknown_tool"
    if a.get("path") not in t["files"]:
        return f"error: no file {a.get('path')!r}", "bad_args"
    if name == "read_file":
        return t["files"][a["path"]], None
    if not a.get("old_text") or "new_text" not in a:
        return "error: old_text and new_text are required", "bad_args"
    n = t["files"][a["path"]].count(a["old_text"])
    if n != 1:
        return f"error: old_text occurs {n} times, expected exactly 1", "edit_mismatch"
    t["files"][a["path"]] = t["files"][a["path"]].replace(a["old_text"], a["new_text"])
    return "ok", None


# AGENT_TEMP=0.6: as clients use it; greedy (the default) lets one early difference decide a whole session
SAMPLE = {"temperature": 0} if not os.environ.get("AGENT_TEMP") else {"temperature": float(os.environ["AGENT_TEMP"]), "top_p": 0.95, "top_k": 20}


def chat(key: str, messages: list) -> dict:
    body = {"model": "eval", **SAMPLE, "max_tokens": 6144, "messages": messages, "tools": TOOLS,
            "chat_template_kwargs": {"enable_thinking": True}}
    req = urllib.request.Request(f"http://127.0.0.1:{ce.PORT}/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    return json.load(urllib.request.urlopen(req, timeout=400))


def solve(key: str, t: dict) -> dict:
    msgs = [{"role": "system", "content": "You are a careful coding agent. Work only through the tools."},
            {"role": "user", "content": "Some functions in this Python project are broken and their tests fail. Find and fix every "
             "bug in the source files with small edits, then run the tests to confirm. Do not rewrite working code. "
             "Say DONE when all tests pass."}]
    r = {"turns": 0, "tokens": 0, "calls": 0, "errors": {}, "end": "turn_limit"}
    t0 = time.time()
    for _ in range(MAX_TURNS):
        try:
            d = chat(key, msgs)
        except urllib.error.HTTPError as e:
            r["end"] = f"http {e.code}: {e.read()[:200]!r}"
            break
        c, m = d["choices"][0], d["choices"][0]["message"]
        r["turns"] += 1
        r["tokens"] += d["usage"]["completion_tokens"]
        r["context"] = d["usage"]["total_tokens"]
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
                res, err = call_tool(t, tc["function"]["name"], json.loads(tc["function"]["arguments"] or "{}"))
            except (ValueError, AttributeError, TypeError):
                res, err = "error: arguments are not a valid JSON object", "bad_json"
            if err:
                r["errors"][err] = r["errors"].get(err, 0) + 1
            msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": res})
    left = run_tests(t)
    r.update(fixed=sum(b not in left for b in t["bugs"]), broke=sum(f not in t["bugs"] for f in left),
             s=round(time.time() - t0, 1), solved=not left)
    return r


def run(q: str, n: int) -> None:
    tasks = make_tasks(n)
    OUT.mkdir(exist_ok=True)
    ce.OUT.mkdir(exist_ok=True)
    srv, key = ce.start(q)
    rows = []
    try:
        ce.wait_ready(srv, q)
        for i, t in enumerate(tasks):
            rows.append({"task": i, **solve(key, t)})
            print(q, rows[-1], flush=True)
    finally:
        ce.stop(srv, q)
        with (OUT / f"{q}.jsonl").open("w") as f:
            f.writelines(json.dumps(r) + "\n" for r in rows)
    rm.log(f"agent_eval {q}: solved {sum(r['solved'] for r in rows)}/{len(rows)}, bugs fixed {sum(r['fixed'] for r in rows)}/{3 * len(rows)}")


def report() -> None:
    print("model  solved  bugs fixed  broke  turns  calls  tokens  max context  s/task  errors")
    for p in sorted(OUT.glob("*.jsonl")):
        v = [json.loads(l) for l in p.open()]
        n = len(v)
        errs: dict[str, int] = {}
        for r in v:
            for k, x in r["errors"].items():
                errs[k] = errs.get(k, 0) + x
        print(f"{p.stem:6s} {sum(r['solved'] for r in v)}/{n}   {sum(r['fixed'] for r in v)}/{3 * n}      {sum(r['broke'] for r in v):3d}  "
              f"{sum(r['turns'] for r in v) / n:5.1f}  {sum(r['calls'] for r in v) / n:5.1f}  {sum(r['tokens'] for r in v) / n:6.0f}  "
              f"{max(r.get('context', 0) for r in v):8d}  {sum(r['s'] for r in v) / n:7.1f}  {errs}")


def selftest() -> None:
    ts = make_tasks(N_TASKS)
    t = json.loads(json.dumps(ts[0]))
    left = run_tests(t)
    print(len(ts), "tasks; planted:", sorted(t["bugs"]), "failing:", left)
    print("chars per project:", [sum(map(len, x["files"].values())) for x in ts[:5]])
    print(call_tool(t, "edit_file", {"path": "mod_a.py", "old_text": "nope", "new_text": ""}))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["run"] and len(a) >= 2:
        run(a[1], int(a[2]) if len(a) > 2 else N_RUN)
    elif a == ["report"]:
        report()
    elif a == ["selftest"]:
        selftest()
    else:
        sys.exit(__doc__)
