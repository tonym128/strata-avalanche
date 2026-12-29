#!/usr/bin/env python3
"""HumanEval through the real server: does a low-bit quant still write correct code?

Usage: code_eval.py run QUANT     (GPU must be free: run through `run_clean.py code`)
       code_eval.py rescore QUANT...   runs the saved answers through the tests again
       code_eval.py report        pass rates, paired differences, speed
Greedy. All 164 problems with thinking off, then every 4th problem with thinking on (max 6,144 tokens).
Answers are executed in a container without network, as nobody, read-only, with CPU and memory limits.
"""
import gzip
import json
import os
import re
import secrets
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import run_matrix as rm

OUT = rm.HERE / "code_eval"
PROBLEMS = [json.loads(l) for l in gzip.open(rm.PROMPTS / "HumanEval.jsonl.gz", "rt")]
PORT = 8191
FULL = {"STRATA_MMVF_ROWS": "1", "STRATA_LFUSE": "1", "STRATA_LFUSE_PAIR": "0"}
NEUTRAL = Path("/home/tonym/Projects/strata-avalanche/patches/qwen4-35b-neutral-profile.bin")
BIN = Path(__file__).resolve().parents[2] / "build-exp/bin"  # fixed copies of engine builds
B42 = rm.HERE.parents[1] / "build-42"   # Strata v0.2.42 with our kernels
LIBS42 = "/home/tonym/Projects/strata/build-42/blas-7.10"   # rocBLAS, hipBLAS and hipBLASLt of TheRock 7.10 (from the official v0.2.42 package)
SETTINGS = {"": {}, "clean": {}, "prod": {"reserve": 256, "spec": 4, "env": {"STRATA_MMVF_ROWS": "1"}},
            "prod3": {"reserve": 256, "env": {"STRATA_MMVF_ROWS": "1"}}, "mmvf": {"env": {"STRATA_MMVF_ROWS": "1"}}, "res256": {"reserve": 256}, "spec2": {"reserve": 256, "spec": 2}, "spec4": {"reserve": 256, "spec": 4},
            "lookup12": {"reserve": 256, "extra": ["--lookup-max-t", "12"]},
            **{f"s{n}p{m}": {"reserve": 256, "spec": n, "env": {"STRATA_MMVF_ROWS": "1"}, "extra": ["--spec-min-p", f"0.{m}"]}
               for n, m in ((4, 3), (4, 5), (5, 3), (5, 5), (6, 5), (6, 7))},
            # production as of 2026-12-25 07:12 (needs STRATA_BIN=build-exp), and drafting over fewer tokens on top of it
            "full": {"reserve": 256, "spec": 4, "env": FULL},
            **{f"px{n}": {"reserve": 256, "spec": 4, "env": {**FULL, "STRATA_MTP_HEAD_PREFIX": str(n * 1024)}} for n in (64, 96)},
            "dv44": {"reserve": 256, "spec": 4, "bin": str(BIN / "strata-0930"), "env": FULL, "extra": ["--mtp-draft-vocab", str(rm.PROMPTS / "draft_vocab_qwen4.bin")]},
            # the next production image: dv44 + single-wave kernel, register lane swaps, extra workgroup, shared-expert merge
            "new": {"reserve": 256, "spec": 4, "bin": str(BIN / "strata-pad"),
                    "env": {**FULL, "STRATA_MMVQ_ONEWAVE": "2", "STRATA_GRID_PAD": "1", "STRATA_LFUSE_PAIR": "1"},
                    "extra": ["--mtp-draft-vocab", str(rm.PROMPTS / "draft_vocab_qwen4.bin")]},
            # Strata v0.2.42 with our kernels, int8 K/V and its own server (stages src42, sw42, rd42)
            "v42": {"prefill": "16384", "reserve": 256, "spec": 4, "kv": "int8", "kv_res": 24576, "drop": ["--expert-cache"], "bin": str(B42 / "bin/strata-42ours"),
                    "env": {**FULL, "STRATA_MMVQ_ONEWAVE": "2", "STRATA_GRID_PAD": "1", "STRATA_LFUSE_PAIR": "1", "STRATA_Q8_PACKED": "0",
                            "STRATA_Q6_PACKED": "0", "STRATA_Q45_PACKED": "0", "STRATA_GDN_SPLIT": "0", "STRATA_HIP_FAST_DEC": "0",
                            "HSA_USERPTR_FOR_PAGED_MEM": "0", "GPU_PINNED_MIN_XFER_SIZE": "1048576"},
                    "extra": ["--expert-cache", "10240", "--mtp-draft-vocab", str(rm.PROMPTS / "draft_vocab_qwen4.bin")]},
            # "new" with one more draft per round (a window of 5 rows)
            "new5": {"reserve": 256, "spec": 5, "bin": str(BIN / "strata-pad"),
                     "env": {**FULL, "STRATA_MMVQ_ONEWAVE": "2", "STRATA_GRID_PAD": "1", "STRATA_LFUSE_PAIR": "1"},
                     "extra": ["--mtp-draft-vocab", str(rm.PROMPTS / "draft_vocab_qwen4.bin")]},
            # "new" with host memory owned by the driver, which Linux cannot move (a move pauses every GPU queue of the process)
            "gtt": {"reserve": 256, "spec": 4, "bin": str(BIN / "strata-pad"),
                    "env": {**FULL, "STRATA_MMVQ_ONEWAVE": "2", "STRATA_GRID_PAD": "1", "STRATA_LFUSE_PAIR": "1", "HSA_USERPTR_FOR_PAGED_MEM": "0"},
                    "extra": ["--mtp-draft-vocab", str(rm.PROMPTS / "draft_vocab_qwen4.bin")]},
            # original Strata 781d7d55 + 0001-qwen4-engine.patch. "stock": what its setup writes for this card and context (see
            # start); "stockfit": the same engine with production's flags (learned profile, k8v4, 256 MiB reserve, Q4_0 head), no switches
            "stock": {"spec": 4, "bin": str(BIN / "strata-upstream"), "extra": ["--spec-min-p", "0.5"]},
            "stockfit": {"spec": 4, "reserve": 256, "bin": str(BIN / "strata-upstream")},
            "s5": {"reserve": 256, "spec": 5, "env": {"STRATA_MMVF_ROWS": "1"}},
            "spec4lookup12": {"reserve": 256, "spec": 4, "extra": ["--lookup-max-t", "12"]}}
RUNNER = r'''
import json, subprocess, sys
for line in sys.stdin:
    j = json.loads(line)
    try:
        r = subprocess.run([sys.executable, "-I", "-c", j["src"]], capture_output=True, text=True, timeout=10, cwd="/tmp")
        ok, err = r.returncode == 0, r.stderr[-300:]
    except subprocess.TimeoutExpired:
        ok, err = False, "timeout"
    print(json.dumps({"id": j["id"], "mode": j["mode"], "ok": ok, "err": err}), flush=True)
'''


SETTINGS["v42n"] = {**SETTINGS["v42"], "bin": str(B42 / "bin/strata-42gate"),   # fewer launches: stages gate42, arch42, st42
                    "env": {**SETTINGS["v42"]["env"], "STRATA_Q4_ARCH": "1", "STRATA_ROUTE_GATE": "1", "STRATA_FUSE_CONVAB": "1"}}
SETTINGS["v42n"]["env"]["STRATA_VERIFY_QDEDUP"] = "1"   # after the exams; the text is the same (stage b642)
DF2 = ["--draft", "dflash2", "--draft-model", str(B42 / "dflash2/qwen4-35b-a3b-dflash2.q4_0.pack"), "--draft-tap", "block-input"]
for _s in (4, 5, 6, 8):   # DFlash2 instead of the MTP draft layer; dfSpC: --spec S, --draft-conf 0.C
    for _c in ("20", "35", "50"):
        SETTINGS[f"v42df{_s}p{_c}"] = {**SETTINGS["v42n"], "spec": _s, "extra": [*SETTINGS["v42n"]["extra"], *DF2, "--draft-conf", f"0.{_c}"]}
for _s in (6, 7, 8):   # the same with the drafter's matrices in Q8_0
    for _c in ("20", "35", "50", "65"):
        SETTINGS[f"v42dq{_s}p{_c}"] = {**SETTINGS["v42df8p35"], "spec": _s,
                                       "extra": [x.replace("q4_0.pack", "q8_0.pack") for x in SETTINGS["v42df8p35"]["extra"][:-1]] + [f"0.{_c}"]}
for _c in ("35", "50", "65"):   # the drafter tuned on this model's replies (drafter_tune/)
    SETTINGS[f"v42tu6p{_c}"] = {**SETTINGS["v42df6p50"], "extra": [x.replace("dflash2.q4_0.pack", "dflash2-tuned.q4_0.pack") for x in SETTINGS["v42df6p50"]["extra"][:-1]] + [f"0.{_c}"]}
for _b in range(1, 16):   # the R9700 paths opened for this card, by family (r9700_16g.hpp); x = exact mode
    for _x in ("", "x"):
        SETTINGS[f"v42dr{_b}{_x}"] = {**SETTINGS["v42df6p50"], "bin": str(B42 / "bin/strata-42r97"), "env": {**SETTINGS["v42df6p50"]["env"], "STRATA_R9700_16G": str(_b), **({"STRATA_R9700_Q4_EXACT": "1"} if _x else {})}}
for _n, _b, _e, _s in (("nt", 7, {"STRATA_R9700_Q4_DF2_TREE": "0"}, 6), ("ntc", 7, {"STRATA_R9700_Q4_DF2_TREE": "0", "STRATA_R9700_Q4_DF2_CHAIN": "0"}, 6),   # copy drafting without the tree
                       ("s8", 5, {}, 8), ("s7", 5, {}, 7), ("nt8", 7, {"STRATA_R9700_Q4_DF2_TREE": "0"}, 8), ("ns", 7, {"STRATA_R9700_Q4_SPINE_SUFFIX": "0"}, 6)):
    SETTINGS[f"v42dr{_n}"] = {**SETTINGS[f"v42dr{_b}"], "spec": _s, "env": {**SETTINGS[f"v42dr{_b}"]["env"], **_e}}
for _b in ("1", "4", "1x", "5x"):   # which family changes the coding sessions
    SETTINGS[f"v42ds{_b}"] = {**SETTINGS[f"v42dr{_b}"], "spec": 8}
_P = "STRATA_R9700_Q4_PF_"
for _n, _o in (("sel", ("LSA", "SELECT", "SEL_F16", "SEL_H16", "TOPK_V2")), ("att", ("PA_PIPE", "PA_FAST", "PA_Q8")), ("mat", ("DEQUANT", "LT", "GEMM_BF16", "FUSE_CAT", "W16_CACHE", "GDN")), ("lsa", ("LSA", "SEL_H16"))):   # prompt family with one part off
    SETTINGS[f"v42dp{_n}"] = {**SETTINGS["v42drs8"], "env": {**SETTINGS["v42drs8"]["env"], **{_P + x: "0" for x in _o}}}
SETTINGS["v42dpsa"] = {**SETTINGS["v42dpsel"], "env": {**SETTINGS["v42dpsel"]["env"], **SETTINGS["v42dpatt"]["env"]}}   # matrix parts only
for _n, _o in (("a", ("DEQUANT", "W16_CACHE")), ("b", ("LT", "GEMM_BF16", "FUSE_CAT")), ("c", ("GDN",))):   # matrix parts, one group off
    SETTINGS[f"v42dps{_n}2"] = {**SETTINGS["v42dpsa"], "env": {**SETTINGS["v42dpsa"]["env"], **{_P + x: "0" for x in _o}}}
for _n, _b, _e, _s, _c in (("nt8", 7, {"STRATA_R9700_Q4_DF2_TREE": "0"}, 8, "50"), ("nt16", 7, {"STRATA_R9700_Q4_DF2_TREE": "0"}, 16, "50"), ("nt32", 7, {"STRATA_R9700_Q4_DF2_TREE": "0", "STRATA_R9700_Q4_DF2_CHAIN": "0"}, 32, "50"),
                           ("s8p35", 5, {}, 8, "35"), ("s8p65", 5, {}, 8, "65"), ("t8", 7, {"STRATA_R9700_Q4_SPINE_SUFFIX": "0"}, 8, "50")):
    SETTINGS[f"v42dr{_n}"] = {**SETTINGS[f"v42dr{_b}"], "spec": _s, "env": {**SETTINGS[f"v42dr{_b}"]["env"], **_e}, "extra": [*SETTINGS[f"v42dr{_b}"]["extra"][:-1], f"0.{_c}"]}
SETTINGS["v42lt"] = {**SETTINGS["v42"], "libs": LIBS42}   # reads prompts 44% faster (stage lt42)

def start(q: str) -> tuple[subprocess.Popen, str]:
    """`q` is a quant, or quant+setting for one of SETTINGS (e.g. I2M+spec4)."""
    base, _, setting = q.partition("+")
    setting = setting.split(".")[0]   # "new.b" repeats "new" under its own file names
    c = rm.variant(base, **SETTINGS[setting])
    libs = c.pop("libs", None)
    cmd, _ = rm.build_cmd(base, 32, c)
    args, i = [], 1
    while i < len(cmd):
        if cmd[i] in ("--tokens-file", "--max-new"):
            i += 2
        elif cmd[i] == "--greedy":
            i += 1
        else:
            args.append(cmd[i])
            i += 1
    stock = setting.startswith("stock")
    if setting == "stock":   # strata_control/setup_config.py, setup.py step 7: neutral profile, int8 K/V streamed, default reserve, own head
        args[args.index("--expert-profile") + 1] = str(NEUTRAL)
        args[args.index("--kv") + 1] = "int8"
        for f in ("--vram-reserve-mib", "--pcie-frac", "--native-head-gguf"):
            k = args.index(f)
            del args[k:k + 2]
    args[args.index("--max-context") + 1] = "131072"  # as in production
    key = secrets.token_hex(16)
    term = B42 / "src-ours/terminal" if setting.startswith("v42") else rm.AVALANCHE / "src/terminal"
    pack = args[args.index("--pack") + 1]
    (OUT / f"{q}.engine.log").unlink(missing_ok=True)  # the engine appends: keep one evaluation per log
    cfg = {"exe": cmd[0], "args": args, "cwd": str(term), "tokenizer": f"{pack}/tokenizer", "model_name": "eval",
           "log": str(OUT / f"{q}.engine.log"), "port": PORT, "backend": "hip", "gpu": 0, "gpus_asked": True,
           "host": "127.0.0.1", "api_key": key, "drafting": "mtp", "open_browser": False,
           "env": {} if stock else {**rm.COMMON_ENV, **c["env"], "STRATA_QFUSE": "1"}}
    if "dflash2" in args:
        cfg["drafting"] = "manual"   # the server keeps the draft arguments as they are (any other mode replaces them)
    if libs:
        cfg["lib_dirs"] = [libs]
    p = OUT / f".{q}.config.json"
    p.touch(mode=0o600)
    p.write_text(json.dumps(cfg))
    with socket.socket() as k:   # a server left over from a stopped run would answer in this one's place
        if k.connect_ex(("127.0.0.1", PORT)) == 0:
            raise SystemExit(f"port {PORT} is in use: stop the old server first")
    srv = subprocess.Popen([sys.executable, "-m", "serve.server", "--engine", "strata", "--config", str(p), "--host",
                            "127.0.0.1", "--port", str(PORT), "--parallel", "1"], cwd=term, start_new_session=True,
                           stdout=open(OUT / f"{q}.server.log", "w"), stderr=subprocess.STDOUT)
    return srv, key


def wait_ready(srv: subprocess.Popen, q: str) -> None:
    for _ in range(180):
        if srv.poll() is not None:
            sys.exit(f"server ended early, see {OUT}/{q}.server.log")
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=2).read()
            return
        except OSError:
            time.sleep(2)
    sys.exit("server not ready after 6 minutes")


def stop(srv: subprocess.Popen, q: str) -> None:
    os.killpg(srv.pid, signal.SIGTERM)
    try:
        srv.wait(timeout=60)
    except subprocess.TimeoutExpired:
        os.killpg(srv.pid, signal.SIGKILL)
    (OUT / f".{q}.config.json").unlink(missing_ok=True)  # holds the one-off key


def ask(key: str, prompt: str, think: bool) -> dict:
    body = {"model": "eval", "temperature": 0, "max_tokens": 6144 if think else 1024,
            "messages": [{"role": "user", "content": "Complete this Python function. Reply with one Python code block "
                          "holding the full function and any imports it needs.\n\n```python\n" + prompt + "```"}],
            "chat_template_kwargs": {"enable_thinking": think}}
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    t0 = time.time()
    d = json.load(urllib.request.urlopen(req, timeout=300))
    c = d["choices"][0]
    return {"text": c["message"].get("content") or "", "finish": c["finish_reason"], "s": round(time.time() - t0, 2),
            "tokens": d["usage"]["completion_tokens"]}


def run(q: str) -> None:
    OUT.mkdir(exist_ok=True)
    srv, key = start(q)
    rows = []
    try:
        wait_ready(srv, q)
        ask(key, PROBLEMS[0]["prompt"], False)  # loads the model
        jobs = [(p, False) for p in PROBLEMS] + [(p, True) for p in PROBLEMS[::4]]
        for p, think in jobs:
            r = ask(key, p["prompt"], think)
            rows.append({"id": p["task_id"], "mode": "think" if think else "direct", **r})
    finally:
        stop(srv, q)
    score(q, rows)


def program(p: dict, text: str) -> str:
    """The problem's own imports and helper functions, the model's code, then the tests."""
    blocks = re.findall(r"```(?:python)?\s*\n(.*?)```", text, re.S)
    whole = [b for b in blocks if f"def {p['entry_point']}" in b]  # not a trailing usage example
    code = (whole or blocks or [text])[-1]
    given = p["prompt"].split(f"def {p['entry_point']}")[0]
    return f"{given}\n{code}\n{p['test']}\ncheck({p['entry_point']})\n"


def score(q: str, rows: list[dict]) -> None:
    """Runs every answer in the sandbox and writes code_eval/<q>.jsonl."""
    by = {p["task_id"]: p for p in PROBLEMS}
    rows = [{**r, "src": program(by[r["id"]], r["text"])} for r in rows]
    ex = subprocess.run(["docker", "run", "--rm", "-i", "--network", "none", "--read-only", "--tmpfs", "/tmp", "--user",
                         "65534:65534", "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--memory", "2g",
                         "--pids-limit", "64", "--cpus", "2", "--entrypoint", "python3", "strata-avalanche:local", "-c", RUNNER],
                        input="".join(json.dumps(r) + "\n" for r in rows), capture_output=True, text=True, timeout=1800)
    res = {(j["id"], j["mode"]): j for j in map(json.loads, ex.stdout.splitlines())}
    assert len(res) == len(rows), ex.stderr[-500:]
    with (OUT / f"{q}.jsonl").open("w") as f:
        for r in rows:
            j = res[r["id"], r["mode"]]
            f.write(json.dumps({**r, "ok": j["ok"], "err": j["err"]}) + "\n")
    rm.log(f"code_eval {q}: " + ", ".join(
        f"{m} {sum(r['ok'] for r in rs)}/{len(rs)}" for m in ("direct", "think")
        for rs in [[{**r, **res[r['id'], r['mode']]} for r in rows if r["mode"] == m]]))


def report() -> None:
    data = {p.stem: {(r["id"], r["mode"]): r for r in map(json.loads, p.open())} for p in sorted(OUT.glob("*.jsonl"))}
    for mode in ("direct", "think"):
        print(f"\n{mode}: {'model':6s} pass  cut-off  mean tokens  tok/s incl. prompt")
        for q, d in data.items():
            v = [r for r in d.values() if r["mode"] == mode]
            print(f"  {q:12s} {sum(r['ok'] for r in v)}/{len(v)}  {sum(r['finish'] == 'length' for r in v):3d}  "
                  f"{sum(r['tokens'] for r in v) / len(v):8.0f}  {sum(r['tokens'] for r in v) / sum(r['s'] for r in v):6.1f}")
        ref = data.get("Q3", {})
        for q, d in data.items():
            if q != "Q3" and ref:
                ks = [k for k in d if k[1] == mode and k in ref]
                print(f"  {q} vs Q3: only {q} passes {sum(d[k]['ok'] and not ref[k]['ok'] for k in ks)}, "
                      f"only Q3 passes {sum(ref[k]['ok'] and not d[k]['ok'] for k in ks)}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["run"] and len(a) == 2:
        run(a[1])
    elif a[:1] == ["rescore"]:
        for f in a[1:]:
            score(f, [json.loads(l) for l in (OUT / f"{f}.jsonl").open()])
    elif a == ["report"]:
        report()
    else:
        sys.exit(__doc__)
