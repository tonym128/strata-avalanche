#!/usr/bin/env python3
"""strata_bench.py: one benchmark run that compares engines/quants of Qwen4-35B-A3B side by side, with standard numbers.

Stages (pick with --stages, default: all but kld):
  speed      generation tok/s, prompt-processing tok/s at several prompt sizes, time to first token, VRAM, board power
             (through the live server, so it measures the tuned engine exactly as chat uses it)
  humaneval  OpenAI HumanEval, 164 problems, greedy pass@1, answers executed in a network-less Docker sandbox
  gsm8k      GSM8K test set, a fixed seeded sample (default 250 of 1,319), greedy, exact numeric match
  samples    a few fixed coding and reasoning prompts; answers saved side by side for the screen (not scored)
  ppl        wikitext-2 perplexity of each GGUF file with llama.cpp's llama-perplexity (the number everyone quotes)
  kld        optional: KL divergence and same-top-token rate against a reference GGUF (e.g. Q8_0), llama.cpp

Every model in the list is visited in order A, B, ..., then in reverse (ABBA), so slow drift of the machine
(heat, background work) hits both sides equally. Speed runs on every visit; scored stages run on the first.

Usage:
  strata_bench.py run [--models models.json] [--stages speed,humaneval,gsm8k,samples,ppl] [--quick] [--out DIR]
  strata_bench.py run --dry-run              print the plan and the checks, change nothing
  strata_bench.py report DIR                  rebuild summary.md and results.csv from DIR/results.json
  strata_bench.py selftest                    offline tests of the parsers and scorers

The API key is read from the deployment's .env and never printed or saved. See README.md next to this file.
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import gzip
import hashlib
import io
import json
import math
import os
import platform
import random
import re
import shlex
import shutil
import signal
import statistics as st
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import zipfile
from pathlib import Path

VERSION = "1.0"
HERE = Path(__file__).resolve().parent
HOME = Path.home()
DEPLOY = Path(os.environ.get("STRATA_COMPOSE_DIR", HOME / "Projects/strata-avalanche"))   # live stack (.env, scripts/)
REPO = Path(os.environ.get("STRATA_REPO", HERE.parents[1] if len(HERE.parents) > 1 else HERE))
MODELS_DIR = Path(os.environ.get("STRATA_MODELS_DIR", "/mnt/storage/models"))
CACHE = Path(os.environ.get("STRATA_BENCH_CACHE", HOME / ".cache/strata-bench"))
LLAMA_IMAGE = os.environ.get("LLAMA_IMAGE", "ghcr.io/ggml-org/llama.cpp:full-vulkan-b12973")   # older ones do not know Qwen4
SANDBOX_IMAGE = os.environ.get("SANDBOX_IMAGE", "python:3.12-slim")

# What the repo calls the two engines (HANDOVER.md, 2026-12-26). 3-bit with the fast switches crashes, so the 3-bit
# entry is q3s: plain switches and the MTP drafter, the 3-bit build that ran clean for 58 minutes.
DEFAULT_MODELS = [
    {"name": "2bit", "label": "2-bit UD-IQ2_M (v0.2.42g, live)", "engine": "v0.2.42g",
     "gguf": "UD-IQ2_M/Qwen4-35B-A3B-UD-IQ2_M-00001-of-*.gguf", "ppl_args": []},
    {"name": "3bit", "label": "3-bit UD-Q3_K_XL (v0.2.42q3s)", "engine": "v0.2.42q3s",
     "gguf": "UD-Q3_K_XL/Qwen4-35B-A3B-UD-Q3_K_XL-00001-of-*.gguf", "ppl_args": ["--cpu-moe"]},
]

URLS = {
    "humaneval": "https://raw.githubusercontent.com/openai/human-eval/master/data/HumanEval.jsonl.gz",
    "gsm8k": "https://raw.githubusercontent.com/openai/grade-school-math/master/grade_school_math/data/test.jsonl",
    "wikitext": "https://huggingface.co/datasets/ggml-org/ci/resolve/main/wikitext-2-raw-v1.zip",  # what llama.cpp's own script uses
}

# The same four prompts as benchmarks/long-context-2026-12-22/live_eval.py, so numbers line up with the repo's history.
GEN_PROMPTS = ["Write a Python class for an LRU cache with tests.", "Explain how TCP congestion control works, in about 500 words.",
               "Write a bash script that backs up a folder with rotation and logging.", "Compare Rust and Go for a network service."]

SAMPLES = [
    ("code", "Write a Python function `merge_intervals(intervals)` that merges overlapping intervals, with a few asserts as tests."),
    ("code", "Write a C function that reverses a singly linked list in place. Include the struct and a short main that prints the result."),
    ("code", "Find the bug and fix it:\n\ndef mean(xs):\n    total = 0\n    for i in range(1, len(xs)):\n        total += xs[i]\n    return total / len(xs)"),
    ("reasoning", "A bat and a ball cost $1.10 in total. The bat costs $1.00 more than the ball. How much does the ball cost? Explain briefly."),
    ("reasoning", "Alice is older than Bob. Carol is younger than Bob. Dave is older than Alice. Who is the second youngest? Explain briefly."),
    ("reasoning", "A train leaves at 14:35 and arrives at 18:10 the same day, with a 25 minute stop. How long was it moving? Show the steps."),
]

STOP = threading.Event()


LOGFILE: Path | None = None


def log(msg: str) -> None:
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + msg
    print(line, flush=True)
    if LOGFILE:
        with open(LOGFILE, "a") as f:
            f.write(line + "\n")


# ---------------------------------------------------------------------------------------------- data

def fetch(name: str, dest: Path | None = None) -> Path:
    CACHE.mkdir(parents=True, exist_ok=True)
    url = URLS[name]
    path = dest or CACHE / url.rsplit("/", 1)[1]
    if not path.exists():
        log(f"downloading {name}: {url}")
        tmp = path.with_suffix(path.suffix + ".part")
        with urllib.request.urlopen(url, timeout=120) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f)
        tmp.rename(path)
    return path


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def humaneval_problems(path: Path | None = None) -> list[dict]:
    p = path or fetch("humaneval")
    opener = gzip.open if str(p).endswith(".gz") else open
    with opener(p, "rt") as f:
        return [json.loads(l) for l in f if l.strip()]


def gsm8k_problems(n: int, path: Path | None = None) -> list[dict]:
    rows = [json.loads(l) for l in open(path or fetch("gsm8k")) if l.strip()]
    for i, r in enumerate(rows):
        r["id"] = f"gsm8k-{i}"
        r["gold"] = r["answer"].rsplit("####", 1)[1].strip().replace(",", "")
    if n and n < len(rows):
        rows = sorted(random.Random(20261228).sample(rows, n), key=lambda r: int(r["id"].split("-")[1]))
    return rows


def wikitext(path: str | None) -> Path:
    if path:
        return Path(path)
    out = CACHE / "wikitext-2-raw" / "wiki.test.raw"
    if not out.exists():
        z = fetch("wikitext")
        with zipfile.ZipFile(z) as zf:
            name = next(n for n in zf.namelist() if n.endswith("wiki.test.raw"))
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(zf.read(name))
    return out


# ---------------------------------------------------------------------------------------------- server

class Server:
    """An OpenAI-style chat endpoint (the live Strata container, or anything else that speaks the same API)."""

    def __init__(self, url: str, key: str | None, model: str = "qwen4-35b-a3b", thinking: bool = False, via: str | None = None):
        """`via`: send chat requests through this URL instead, e.g. `dashd proxy` on :8754, so dashd records every call."""
        self.url, self.key, self.model, self.thinking = url.rstrip("/"), key, model, thinking
        self.via = via.rstrip("/") if via else None
        self.tags: dict[str, str] = {}      # X-Dashd-Project / -Session / -Agent; the proxy strips them before forwarding

    def _req(self, path: str, body: dict) -> urllib.request.Request:
        h = {"Content-Type": "application/json", **self.tags}
        if self.key:
            h["Authorization"] = "Bearer " + self.key
        return urllib.request.Request((self.via or self.url) + path, json.dumps(body).encode(), h)

    def healthy(self) -> bool:
        try:
            urllib.request.urlopen(self.url + "/health", timeout=5).read()
            return True
        except OSError:
            return False

    def wait(self, timeout_s: float = 1800) -> None:
        t0 = time.time()
        while time.time() - t0 < timeout_s:
            if self.healthy():
                return
            time.sleep(3)
        raise RuntimeError(f"server at {self.url} not healthy after {timeout_s:.0f} s")

    def chat(self, prompt: str, max_tokens: int, stream: bool = True, timeout: float = 1800, thinking: bool | None = None,
             sampling: dict | None = None) -> dict:
        """One request, greedy unless `sampling` says otherwise. Returns text, token counts and client-side timings (seconds)."""
        body = {"model": self.model, "temperature": 0, **({"max_tokens": max_tokens} if max_tokens else {}), "stream": stream,
                "messages": [{"role": "user", "content": prompt}],
                "chat_template_kwargs": {"enable_thinking": self.thinking if thinking is None else thinking}, **(sampling or {})}
        if stream:
            body["stream_options"] = {"include_usage": True}
        t0 = time.perf_counter()
        r = urllib.request.urlopen(self._req("/v1/chat/completions", body), timeout=timeout)
        if not stream:
            d = json.load(r)
            t1 = time.perf_counter()
            u = d.get("usage") or {}
            m = d["choices"][0]["message"]
            return {"text": m.get("content") or "", "reasoning": m.get("reasoning_content") or "",
                    "prompt_tokens": u.get("prompt_tokens"), "completion_tokens": u.get("completion_tokens"),
                    "total_s": t1 - t0, "ttft_s": None, "finish": d["choices"][0].get("finish_reason")}
        text, reasoning, first, last, chunks, usage, finish = [], [], None, None, 0, {}, None
        for raw in r:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            try:
                d = json.loads(data)
            except json.JSONDecodeError:
                continue
            if d.get("usage"):
                usage = d["usage"]
            for c in d.get("choices") or []:
                delta = c.get("delta") or {}
                piece = (delta.get("content") or "") + (delta.get("reasoning_content") or "")
                if piece:
                    now = time.perf_counter()
                    first = first or now
                    last = now
                    chunks += 1
                    (reasoning if delta.get("reasoning_content") else text).append(piece)
                finish = c.get("finish_reason") or finish
        t1 = time.perf_counter()
        ct = usage.get("completion_tokens")
        return {"text": "".join(text), "reasoning": "".join(reasoning), "prompt_tokens": usage.get("prompt_tokens"),
                "completion_tokens": ct if ct is not None else chunks, "tokens_estimated": ct is None,
                "ttft_s": (first - t0) if first else None, "gen_s": (last - first) if first and last else None,
                "total_s": t1 - t0, "finish": finish}


def live_engine(default: str = "v0.2.42g") -> str:
    """The engine whose .env.NAME is the live .env, so the run ends with what it started with. `default` when none
    matches, e.g. when resuming after a crash that left a temporary bench-* engine selected."""
    with contextlib.suppress(OSError):
        live = (DEPLOY / ".env").read_bytes()
        for f in sorted(DEPLOY.glob(".env.v*")):
            if f.read_bytes() == live:
                return f.name[len(".env."):]
    return default


@contextlib.contextmanager
def performance_profile(wanted: bool = True):
    """The `performance` power profile while the block runs, then the one from before (as the repo's own tests do)."""
    old = None
    if wanted:
        with contextlib.suppress(Exception):
            old = subprocess.run(["powerprofilesctl", "get"], capture_output=True, text=True, timeout=5).stdout.strip()
            subprocess.run(["powerprofilesctl", "set", "performance"], check=True, timeout=5)
            log(f"power profile: performance (was {old})")
    try:
        yield
    finally:
        if old:
            subprocess.run(["powerprofilesctl", "set", old], check=False)


def api_key(env_file: Path) -> str | None:
    if not env_file.exists():
        return None
    m = re.search(r'^API_KEY=["\']?([^"\'\n]+)', env_file.read_text(), re.M)
    return m.group(1) if m else None


class EngineLog:
    """The engine's own timings (docker/strata-qwen4/data/run/engine.log), as benchmarks/live-checks/ab.py reads them."""
    GEN = re.compile(r"tok/s\), (\d+) generated in (\d+) ms(?:.*?drafts accepted (\d+) of)?")
    READ = re.compile(r"\+ (\d+) read in (\d+) ms")

    def __init__(self, path: Path | None):
        self.path = path if path and path.exists() else None

    def mark(self) -> int:
        return self.path.stat().st_size if self.path else 0

    def since(self, pos: int) -> dict | None:
        if not self.path:
            return None
        time.sleep(1)
        with self.path.open("rb") as f:
            f.seek(pos)
            t = f.read().decode(errors="replace")
        g = [(int(a), int(b)) for a, b, _ in self.GEN.findall(t)]
        p = [(int(a), int(b)) for a, b in self.READ.findall(t)]
        out = {}
        if g and sum(b for _, b in g):
            out.update(gen_tokens=sum(a for a, _ in g), gen_ms=sum(b for _, b in g), gen_tok_s=sum(a for a, _ in g) / sum(b for _, b in g) * 1e3)
        if p and sum(b for _, b in p):
            out.update(read_tokens=sum(a for a, _ in p), read_ms=sum(b for _, b in p), read_tok_s=sum(a for a, _ in p) / sum(b for _, b in p) * 1e3)
        return out or None


# ---------------------------------------------------------------------------------------------- GPU sensors

class GPU:
    """amdgpu sysfs: VRAM, busy %, board power. Missing files give None, never an error."""

    def __init__(self):
        self.dev = None
        for d in sorted(Path("/sys/class/drm").glob("card*/device")):
            if (d / "mem_info_vram_used").exists():
                tot = self._int(d / "mem_info_vram_total") or 0
                if not self.dev or tot > (self._int(self.dev / "mem_info_vram_total") or 0):
                    self.dev = d
        self.hwmon = next(iter(sorted(self.dev.glob("hwmon/hwmon*")))) if self.dev else None

    @staticmethod
    def _int(p: Path) -> int | None:
        try:
            return int(p.read_text().split()[0])
        except (OSError, ValueError, IndexError):
            return None

    def vram_used(self) -> int | None:
        return self._int(self.dev / "mem_info_vram_used") if self.dev else None

    def vram_total(self) -> int | None:
        return self._int(self.dev / "mem_info_vram_total") if self.dev else None

    def busy(self) -> int | None:
        return self._int(self.dev / "gpu_busy_percent") if self.dev else None

    def power_w(self) -> float | None:
        if not self.hwmon:
            return None
        for n in ("power1_average", "power1_input"):
            v = self._int(self.hwmon / n)
            if v is not None:
                return v / 1e6
        return None

    def name(self) -> str:
        if not self.dev:
            return "unknown"
        try:
            r = subprocess.run(["rocm-smi", "--showproductname", "--json"], capture_output=True, text=True, timeout=10)
            d = json.loads(r.stdout)
            card = next(iter(d.values()))
            return card.get("Card Series") or card.get("Card series") or card.get("Card SKU") or "amdgpu"
        except Exception:
            return f"amdgpu ({self.dev.parent.name}, device {(self.dev / 'device').read_text().strip() if (self.dev / 'device').exists() else '?'})"


class Sampler:
    """Samples VRAM, busy % and power 5 times a second while a block runs."""

    def __init__(self, gpu: GPU):
        self.gpu, self.rows, self._stop = gpu, [], threading.Event()

    def __enter__(self):
        self.t = threading.Thread(target=self._run, daemon=True)
        self.t.start()
        return self

    def _run(self):
        while not self._stop.is_set():
            self.rows.append((time.time(), self.gpu.vram_used(), self.gpu.busy(), self.gpu.power_w()))
            self._stop.wait(0.2)

    def __exit__(self, *a):
        self._stop.set()
        self.t.join()

    def summary(self) -> dict:
        v = [r[1] for r in self.rows if r[1] is not None]
        p = [r[3] for r in self.rows if r[3] is not None]
        b = [r[2] for r in self.rows if r[2] is not None]
        return {"vram_peak_gib": max(v) / 2**30 if v else None, "power_avg_w": st.mean(p) if p else None,
                "power_peak_w": max(p) if p else None, "busy_avg_pct": st.mean(b) if b else None}


# ---------------------------------------------------------------------------------------------- engines

class Engines:
    """Switches the live container between engines with the deployment's own scripts/switch_engine.sh NAME."""

    def __init__(self, args, server: Server):
        self.args, self.server, self.current = args, server, None

    def switch(self, m: dict) -> None:
        if self.args.no_switch:
            log(f"--no-switch: assuming {m['label']} is what the server runs now")
        elif self.current != m.get("engine") or m.get("switch"):
            cmd = (m.get("switch") or self.args.switch_cmd).format(engine=m.get("engine", ""), deploy=DEPLOY)
            log(f"switching engine: {cmd}")
            subprocess.run(cmd, shell=True, check=True)
        self.current = m.get("engine")
        log("waiting for the server (the first request loads the model, about 50 s)")
        self.server.wait()
        t0 = time.time()
        self.server.chat("hi", 4, stream=False)
        m.setdefault("_load_s", round(time.time() - t0, 1))

    def stop_container(self) -> None:
        subprocess.run(["docker", "stop", self.args.container], check=False, stdout=subprocess.DEVNULL)

    def start_container(self) -> None:
        subprocess.run(["docker", "start", self.args.container], check=False, stdout=subprocess.DEVNULL)

    def restore(self) -> None:
        if self.args.no_switch or not self.args.restore:
            return
        if self.current != self.args.restore:
            cmd = self.args.switch_cmd.format(engine=self.args.restore, deploy=DEPLOY)
            log(f"restoring the live engine: {cmd}")
            subprocess.run(cmd, shell=True, check=False)
            self.current = self.args.restore


# ---------------------------------------------------------------------------------------------- stage: speed

def filler(chars: int, nonce: str, text: str) -> str:
    """Natural text of about `chars` characters, starting with a unique line so no prompt cache can reuse it."""
    out, i = [f"[run {nonce}] Read the following text, then answer the question at the end.\n\n"], 0
    while sum(map(len, out)) < chars:
        out.append(text[i:i + 4000])
        i = (i + 4000) % max(1, len(text) - 4000)
    s = "".join(out)[:chars]
    return s + "\n\nQuestion: in one word, what is the main topic of the text above?"


def speed(srv: Server, gpu: GPU, elog: EngineLog, args) -> dict:
    corpus = (Path(args._wikitext).read_text(errors="replace") if args._wikitext and Path(args._wikitext).exists()
              else " ".join(GEN_PROMPTS * 50))
    res: dict = {}
    idle_vram = gpu.vram_used()
    res["vram_loaded_gib"] = idle_vram / 2**30 if idle_vram else None
    # 1. time to first token on a short chat prompt
    tt = [srv.chat(f"[{random.random():.9f}] Say hello in five words.", 16)["ttft_s"] for _ in range(args.reps)]
    tt = [x for x in tt if x is not None]
    res["ttft_short_ms"] = [x * 1e3 for x in tt]
    # 2. generation: the repo's 4 standard prompts, greedy, max 512 tokens, every rep
    rows, pos = [], elog.mark()
    with Sampler(gpu) as smp:
        for _ in range(args.reps):
            for p in GEN_PROMPTS:
                r = srv.chat(p, args.gen_tokens)
                if r["gen_s"] and r["completion_tokens"] and r["completion_tokens"] > 1:
                    rows.append((r["completion_tokens"] - 1) / r["gen_s"])
    res["gen_tok_s"] = rows
    res["gen_engine_log"] = elog.since(pos)
    res.update({f"gen_{k}": v for k, v in smp.summary().items()})
    # 3. prompt processing: fresh prompts of several sizes; calibrate characters per token first
    probe = srv.chat(filler(4000, f"cal{random.random():.6f}", corpus), 1)
    cpt = 4000 / probe["prompt_tokens"] if probe.get("prompt_tokens") else 3.6
    res["pp"] = {}
    with Sampler(gpu) as smp2:
        for n in args.pp_sizes:
            xs, toks, pos = [], [], elog.mark()
            for _ in range(args.reps):
                r = srv.chat(filler(int(n * cpt), f"{n}-{random.random():.9f}", corpus), 1)
                if r["ttft_s"] and r["prompt_tokens"]:
                    xs.append(r["prompt_tokens"] / r["ttft_s"])
                    toks.append(r["prompt_tokens"])
            res["pp"][str(n)] = {"tok_s": xs, "prompt_tokens": toks, "engine_log": elog.since(pos)}
    res["vram_peak_gib"] = max(x for x in (smp.summary()["vram_peak_gib"], smp2.summary()["vram_peak_gib"]) if x is not None) \
        if any(x is not None for x in (smp.summary()["vram_peak_gib"], smp2.summary()["vram_peak_gib"])) else None
    return res


# ---------------------------------------------------------------------------------------------- stage: humaneval

CODE_RE = re.compile(r"```(?:python|py)?[ \t]*\n(.*?)```", re.S)


def extract_code(text: str) -> str:
    blocks = CODE_RE.findall(text)
    if blocks:
        return max(blocks, key=len)
    m = re.search(r"```(?:python|py)?[ \t]*\n(.*)", text, re.S)   # cut off before the closing fence
    return m.group(1) if m else text


def humaneval_program(prob: dict, answer: str) -> str:
    """Prompt (imports and helper functions) with a stub body, then the model's code, then the official tests."""
    code = extract_code(answer)
    if re.search(rf"^\s*def\s+{re.escape(prob['entry_point'])}\s*\(", code, re.M):
        head = prob["prompt"].rstrip() + "\n    pass\n\n"
        body = code
    else:                      # the model continued the function body only
        head, body = prob["prompt"], code
    return f"{head}{body}\n\n{prob['test']}\n\ncheck({prob['entry_point']})\n"


RUNNER = r'''
import json, os, subprocess, sys
res = {}
d = sys.argv[1]
for name in sorted(os.listdir(d)):
    if not name.endswith(".py"):
        continue
    try:
        r = subprocess.run([sys.executable, "-I", os.path.join(d, name)], capture_output=True, timeout=float(sys.argv[2]), cwd="/tmp")
        res[name[:-3]] = {"ok": r.returncode == 0, "err": r.stderr.decode(errors="replace")[-300:]}
    except subprocess.TimeoutExpired:
        res[name[:-3]] = {"ok": False, "err": "timeout"}
print(json.dumps(res))
'''


def execute(programs: dict[str, str], mode: str, timeout_s: float = 10) -> dict:
    """Runs each program; returns {id: {"ok": bool, "err": str}}. Docker mode: no network, 1 GiB, read-only."""
    with tempfile.TemporaryDirectory(prefix="strata-bench-exec-") as tmp:
        t = Path(tmp)
        (t / "progs").mkdir()
        for k, src in programs.items():
            (t / "progs" / (re.sub(r"[^A-Za-z0-9_.-]", "_", k) + ".py")).write_text(src)
        (t / "runner.py").write_text(RUNNER)
        if mode == "docker":
            # --user: the temp folder is mode 700, and root without capabilities cannot read another user's files
            cmd = ["docker", "run", "--rm", "--user", f"{os.getuid()}:{os.getgid()}", "--network", "none", "--memory", "1g", "--cpus", "2", "--pids-limit", "256",
                   "--read-only", "--tmpfs", "/tmp:size=256m", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
                   "-v", f"{t}:/w:ro", SANDBOX_IMAGE, "python", "-I", "/w/runner.py", "/w/progs", str(timeout_s)]
        else:
            cmd = [sys.executable, "-I", str(t / "runner.py"), str(t / "progs"), str(timeout_s)]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s * len(programs) + 300)
        if r.returncode:
            raise RuntimeError(f"code runner failed: {r.stderr[-500:]}")
        out = json.loads(r.stdout.strip().splitlines()[-1])
    keymap = {re.sub(r"[^A-Za-z0-9_.-]", "_", k): k for k in programs}
    return {keymap.get(k, k): v for k, v in out.items()}


def humaneval(srv: Server, args, outdir: Path, name: str) -> dict:
    probs = humaneval_problems()
    if args.humaneval_n and args.humaneval_n < len(probs):
        probs = probs[:args.humaneval_n]
    rows, progs = [], {}
    for i, p in enumerate(probs):
        q = ("Complete the following Python function. Reply with the whole function, including any imports it needs, "
             "in one ```python code block.\n\n```python\n" + p["prompt"] + "```")
        r = srv.chat(q, args.code_tokens)
        progs[p["task_id"]] = humaneval_program(p, r["text"])
        rows.append({"id": p["task_id"], "answer": r["text"], "tokens": r["completion_tokens"], "finish": r["finish"]})
        if (i + 1) % 20 == 0:
            log(f"  humaneval {name}: {i + 1}/{len(probs)}")
    ran = execute(progs, args.exec)
    for r in rows:
        r.update(ok=ran.get(r["id"], {}).get("ok", False), err=ran.get(r["id"], {}).get("err", ""))
    (outdir / f"humaneval.{name}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    return {"passed": sum(r["ok"] for r in rows), "total": len(rows), "ids": {r["id"]: r["ok"] for r in rows}}


# ---------------------------------------------------------------------------------------------- stage: gsm8k

def gsm8k_answer(text: str) -> str | None:
    m = re.findall(r"####\s*\$?\s*(-?[\d,]*\.?\d+)", text)
    if not m:
        m = re.findall(r"\\boxed\{\s*\$?(-?[\d,]*\.?\d+)", text)
    if not m:
        m = re.findall(r"(-?\d[\d,]*\.?\d*)", text)
    if not m:
        return None
    return m[-1].replace(",", "").rstrip(".")


def same_number(a: str | None, b: str) -> bool:
    if a is None:
        return False
    try:
        return abs(float(a) - float(b)) < 1e-6
    except ValueError:
        return a.strip() == b.strip()


def gsm8k(srv: Server, args, outdir: Path, name: str) -> dict:
    probs = gsm8k_problems(args.gsm8k_n)
    rows = []
    for i, p in enumerate(probs):
        q = p["question"] + "\n\nSolve it step by step. On the last line write only the final answer as `#### <number>`."
        r = srv.chat(q, args.math_tokens)
        a = gsm8k_answer(r["text"])
        rows.append({"id": p["id"], "gold": p["gold"], "pred": a, "ok": same_number(a, p["gold"]), "tokens": r["completion_tokens"], "finish": r["finish"]})
        if (i + 1) % 50 == 0:
            log(f"  gsm8k {name}: {i + 1}/{len(probs)}, {sum(x['ok'] for x in rows)} right")
    (outdir / f"gsm8k.{name}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    return {"correct": sum(r["ok"] for r in rows), "total": len(rows), "ids": {r["id"]: r["ok"] for r in rows}}


# ---------------------------------------------------------------------------------------------- stage: samples

def samples(srv: Server, args, outdir: Path, name: str) -> dict:
    rows = []
    for kind, p in SAMPLES:
        r = srv.chat(p, args.sample_tokens)
        tps = (r["completion_tokens"] - 1) / r["gen_s"] if r.get("gen_s") and r["completion_tokens"] > 1 else None
        rows.append({"kind": kind, "prompt": p, "answer": r["text"], "tokens": r["completion_tokens"], "tok_s": tps})
    (outdir / f"samples.{name}.json").write_text(json.dumps(rows, indent=1))
    return {"count": len(rows)}


# ---------------------------------------------------------------------------------------------- stage: ppl / kld

PPL_RE = re.compile(r"Final estimate: PPL = ([\d.]+) \+/- ([\d.]+)")
KLD_RE = re.compile(r"Mean\s+KLD:\s+([\d.]+)\s+±\s+([\d.]+)")
TOP_RE = re.compile(r"Same top p:\s+([\d.]+)\s+±\s+([\d.]+)\s*%")
DPPL_RE = re.compile(r"Mean\s+PPL\(Q\)\s*/\s*PPL\(base\):\s+([\d.]+)\s+±\s+([\d.]+)")


def gguf_path(pattern: str) -> Path:
    p = Path(pattern)
    if not p.is_absolute():
        p = MODELS_DIR / p
    hits = sorted(p.parent.glob(p.name))
    if not hits:
        raise FileNotFoundError(f"no GGUF matches {p}")
    return hits[0]


def gpu_groups() -> list[str]:
    """--group-add for whichever host groups own the render nodes, as numbers."""
    gids = sorted({p.stat().st_gid for p in Path("/dev/dri").glob("*") if p.is_char_device()})
    return [x for g in gids for x in ("--group-add", str(g))]


def llama_tool(args, model: Path, text: Path, extra: list[str], out_dir: Path) -> tuple[list[str], dict]:
    """Command for llama-perplexity: a local binary (--llama-perplexity) or llama.cpp's Vulkan Docker image."""
    if args.llama_perplexity:
        return [args.llama_perplexity, "-m", str(model), "-f", str(text), *extra], {}
    cmd = ["docker", "run", "--rm", "--device", "/dev/dri", "--security-opt", "no-new-privileges",
           "-v", f"{model.parent}:/m:ro", "-v", f"{text.parent}:/d:ro", "-v", f"{out_dir}:/o",
           "--user", f"{os.getuid()}:{os.getgid()}", *gpu_groups(),
           LLAMA_IMAGE, "--perplexity", "-m", f"/m/{model.name}", "-f", f"/d/{text.name}"]
    return cmd + [x.replace(str(out_dir), "/o") for x in extra], {}


def run_tool(cmd: list[str], logfile: Path) -> str:
    log("  " + " ".join(shlex.quote(c) for c in cmd))
    with open(logfile, "w") as f:
        r = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, text=True)
    out = logfile.read_text(errors="replace")
    if r.returncode:
        raise RuntimeError(f"llama-perplexity exited {r.returncode}; see {logfile}")
    return out


def ppl(m: dict, args, outdir: Path) -> dict:
    model, text = gguf_path(m["gguf"]), wikitext(args.wikitext)
    extra = ["-c", str(args.ppl_ctx), "-b", "512", "-ngl", "99", "-t", str(args.threads), *m.get("ppl_args", [])]
    if args.ppl_chunks:
        extra += ["--chunks", str(args.ppl_chunks)]
    cmd, _ = llama_tool(args, model, text, extra, outdir)
    out = run_tool(cmd, outdir / f"ppl.{m['name']}.log")
    x = PPL_RE.search(out)
    if not x:
        raise RuntimeError(f"no 'Final estimate' in {outdir / ('ppl.' + m['name'] + '.log')}")
    return {"ppl": float(x[1]), "ppl_err": float(x[2]), "file": model.name, "ctx": args.ppl_ctx, "chunks": args.ppl_chunks or "all"}


def kld_base(args, outdir: Path) -> Path:
    base = outdir / "kld-base.bin"
    if not base.exists():
        ref, text = Path(args.kld_ref), wikitext(args.wikitext)
        extra = ["-c", str(args.ppl_ctx), "-b", "512", "-ngl", "99", "-t", str(args.threads), *args.kld_ref_args.split(),
                 "--chunks", str(args.kld_chunks), "--kl-divergence-base", str(base)]
        cmd, _ = llama_tool(args, ref, text, extra, outdir)
        run_tool(cmd, outdir / "kld-base.log")
    return base


def kld(m: dict, args, outdir: Path) -> dict:
    base = kld_base(args, outdir)
    model, text = gguf_path(m["gguf"]), wikitext(args.wikitext)
    extra = ["-c", str(args.ppl_ctx), "-b", "512", "-ngl", "99", "-t", str(args.threads), *m.get("ppl_args", []),
             "--chunks", str(args.kld_chunks), "--kl-divergence-base", str(base), "--kl-divergence"]
    cmd, _ = llama_tool(args, model, text, extra, outdir)
    out = run_tool(cmd, outdir / f"kld.{m['name']}.log")
    k, t, d = KLD_RE.search(out), TOP_RE.search(out), DPPL_RE.search(out)
    if not k:
        raise RuntimeError(f"no 'Mean KLD' in kld.{m['name']}.log")
    return {"kld": float(k[1]), "kld_err": float(k[2]), "same_top_pct": float(t[1]) if t else None,
            "ppl_ratio": float(d[1]) if d else None, "ref": Path(args.kld_ref).name, "chunks": args.kld_chunks}


# ---------------------------------------------------------------------------------------------- dashd

DASHD_DB = Path(os.environ.get("DASHD_DB", HOME / ".local/share/dashd/dashboard.db"))


def dashd_proxy_start(upstream: str, listen: str, exe: str = "dashd") -> subprocess.Popen | None:
    """Starts `dashd proxy` in front of the engine, so dashd records every benchmark call ($0, local model)."""
    if not shutil.which(exe) and not Path(exe).exists():
        log(f"dashd not found ({exe}); calls will not be recorded in dashd")
        return None
    host, _, port = listen.rpartition(":")
    with contextlib.suppress(OSError):
        urllib.request.urlopen(f"http://{listen}/", timeout=2)
        log(f"something already listens on {listen}; using it as the dashd proxy")
        return None
    p = subprocess.Popen([exe, "proxy", "-upstream", upstream, "-listen", listen, "-free"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
    if p.poll() is not None:
        log("dashd proxy exited at once; calls will not be recorded in dashd")
        return None
    log(f"dashd proxy on {listen} -> {upstream}")
    return p


def dashd_pull(project: str, since: float, db: Path = DASHD_DB) -> list[dict]:
    """What dashd recorded for this run, per session (one session per model or rung), read straight from its SQLite file."""
    if not db.exists():
        return []
    import sqlite3
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=10)
    cols = {r[1] for r in con.execute("PRAGMA table_info(call)")}
    lat = "response_seconds" in cols
    q = ("SELECT session_uid, model, input_tokens, output_tokens, reasoning_tokens"
         + (", response_seconds, first_token_seconds" if lat else ", NULL, NULL")
         + " FROM call WHERE project = ? AND ts >= ?")
    by: dict[str, dict] = {}
    for sess, model, inp, out, rea, resp, ft in con.execute(q, (project, int(since) - 60)):
        d = by.setdefault(sess, {"session": sess, "models": set(), "calls": 0, "input_tokens": 0, "output_tokens": 0, "resp": [], "first": [], "gen": []})
        d["models"].add(model)
        d["calls"] += 1
        d["input_tokens"] += inp or 0
        d["output_tokens"] += (out or 0) + (rea or 0)
        if resp:
            d["resp"].append(resp)
        if ft:
            d["first"].append(ft)
            if resp and resp > ft and (out or 0) > 32:
                d["gen"].append(((out or 0) + (rea or 0) - 1) / (resp - ft))
    con.close()
    rows = []
    for d in by.values():
        rows.append({"session": d["session"], "models": sorted(d["models"]), "calls": d["calls"], "input_tokens": d["input_tokens"],
                     "output_tokens": d["output_tokens"], "response_p50_s": med(d["resp"]), "first_token_p50_s": med(d["first"]),
                     "gen_tok_s_p50": med(d["gen"])})
    return sorted(rows, key=lambda r: r["session"])


def dashd_table(rows: list[dict]) -> str:
    if not rows:
        return "dashd recorded nothing for this run (was the proxy running?).\n"
    out = ["| dashd session | Calls | Tokens in | Tokens out | First token p50 (s) | Response p50 (s) | Generation p50 (tok/s) |",
           "|---|---:|---:|---:|---:|---:|---:|"]
    for r in rows:
        out.append(f"| {r['session']} | {r['calls']} | {r['input_tokens']:,} | {r['output_tokens']:,} | {fmt(r['first_token_p50_s'])} | "
                   f"{fmt(r['response_p50_s'])} | {fmt(r['gen_tok_s_p50'], 'tok/s')} |")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------------------------- statistics + report

def med(xs):
    xs = [x for x in (xs or []) if x is not None]
    return st.median(xs) if xs else None


def paired(a: dict, b: dict) -> dict | None:
    """b against a, question by question: difference in points with a 95% interval (as exam_eval.py reports it)."""
    ids = [i for i in a if i in b]
    if not ids:
        return None
    won = sum(b[i] and not a[i] for i in ids)
    lost = sum(a[i] and not b[i] for i in ids)
    n = len(ids)
    d = (won - lost) / n
    se = math.sqrt(max(won + lost - (won - lost) ** 2 / n, 0)) / n
    return {"n": n, "won": won, "lost": lost, "diff_pts": 100 * d, "lo": 100 * (d - 1.96 * se), "hi": 100 * (d + 1.96 * se)}


def metrics(r: dict) -> list[tuple[str, str, float | None, str, str]]:
    """(key, metric, value, unit, detail) rows for one model; speed values are medians over every visit."""
    rows = []
    sp = r.get("speed") or []
    def all_(f):
        return [x for v in sp for x in (f(v) or [])]
    g = all_(lambda v: v.get("gen_tok_s"))
    if g:
        rows.append(("gen", "Generation (tok/s, client)", med(g), "tok/s", f"median of {len(g)}, {min(g):.1f}-{max(g):.1f}"))
    el = [v["gen_engine_log"]["gen_tok_s"] for v in sp if (v.get("gen_engine_log") or {}).get("gen_tok_s")]
    if el:
        rows.append(("gen_engine", "Generation (tok/s, engine log)", med(el), "tok/s", f"{len(el)} visits, {min(el):.1f}-{max(el):.1f}"))
    sizes = sorted({int(k) for v in sp for k in (v.get("pp") or {})})
    for n in sizes:
        xs = all_(lambda v: (v.get("pp") or {}).get(str(n), {}).get("tok_s"))
        toks = all_(lambda v: (v.get("pp") or {}).get(str(n), {}).get("prompt_tokens"))
        if xs:
            rows.append((f"pp{n}", f"Prompt processing, ~{n:,} tokens (tok/s)", med(xs), "tok/s",
                         f"median of {len(xs)}, prompts of {int(med(toks)):,} tokens"))
        if n == max(sizes):
            ttft_long = [t / x for t, x in zip(toks, xs)] if xs and toks else None
            if ttft_long:
                rows.append((f"ttft{n}", f"Time to first token, ~{n:,}-token prompt (s)", med(ttft_long), "s", ""))
    t = all_(lambda v: v.get("ttft_short_ms"))
    if t:
        rows.append(("ttft", "Time to first token, short prompt (ms)", med(t), "ms", f"median of {len(t)}"))
    for k, label, unit in (("vram_loaded_gib", "VRAM used, model loaded (GiB)", "GiB"), ("vram_peak_gib", "VRAM peak during the tests (GiB)", "GiB"),
                           ("gen_power_avg_w", "Board power while generating (W)", "W")):
        xs = [v.get(k) for v in sp if v.get(k) is not None]
        if xs:
            rows.append((k, label, max(xs) if "peak" in k else med(xs), unit, ""))
    pw = med([v.get("gen_power_avg_w") for v in sp])
    if g and pw:
        rows.append(("tok_per_j", "Generation per watt (tok/s per W)", med(g) / pw, "tok/J", ""))
    if r.get("ppl"):
        p = r["ppl"]
        rows.append(("ppl", "Wikitext-2 perplexity (lower is better)", p["ppl"], "", f"± {p['ppl_err']:.3f}, ctx {p['ctx']}, chunks {p['chunks']}"))
    if r.get("kld"):
        k = r["kld"]
        rows.append(("kld", f"KL divergence from {k['ref']} (lower is better)", k["kld"], "", f"± {k['kld_err']:.4f}"))
        if k.get("same_top_pct") is not None:
            rows.append(("same_top", f"Same top token as {k['ref']} (%)", k["same_top_pct"], "%", ""))
    if r.get("humaneval"):
        h = r["humaneval"]
        rows.append(("humaneval", "HumanEval pass@1 (%)", 100 * h["passed"] / h["total"], "%", f"{h['passed']}/{h['total']}"))
    if r.get("gsm8k"):
        h = r["gsm8k"]
        rows.append(("gsm8k", "GSM8K accuracy (%)", 100 * h["correct"] / h["total"], "%", f"{h['correct']}/{h['total']}"))
    if r.get("contest"):
        h = r["contest"]
        rows.append(("contest", "Autumn 2026 contest problems solved (%)", 100 * h["solved"] / h["total"], "%",
                     f"{h['solved']}/{h['total']} in {h['minutes']:.0f} min, {h.get('cut_off', 0)} cut short"))
    return rows


def fmt(v, unit=""):
    if v is None:
        return "-"
    if unit in ("tok/s", "ms", "W") or abs(v) >= 100:
        return f"{v:,.0f}" if abs(v) >= 100 else f"{v:.1f}"
    return f"{v:.3f}" if abs(v) < 10 else f"{v:.1f}"


def report(res: dict, outdir: Path) -> str:
    models = res["models"]
    per = {m["name"]: {k: (lab, v, u, d) for k, lab, v, u, d in metrics(res["results"].get(m["name"], {}))} for m in models}
    keys = []
    for m in models:
        for k in per[m["name"]]:
            if k not in keys:
                keys.append(k)
    base = models[0]["name"]
    head = "| Metric | " + " | ".join(m["label"] for m in models) + "".join(f" | {m['name']} vs {base}" for m in models[1:]) + " |"
    lines = ["# Strata benchmark: " + " vs ".join(m["label"] for m in models), "",
             f"Run {res['meta'].get('started')} on {res['meta'].get('gpu')}, {res['meta'].get('host', '')}. Script v{VERSION}.", "",
             head, "|" + "---|" * (1 + len(models) + len(models) - 1)]
    csv_rows = []
    for k in keys:
        lab = next(per[m["name"]][k][0] for m in models if k in per[m["name"]])
        cells, vals = [], []
        for m in models:
            x = per[m["name"]].get(k)
            vals.append(x[1] if x else None)
            cells.append(fmt(x[1], x[2]) + (f" ({x[3]})" if x and x[3] and k in ("humaneval", "gsm8k", "contest") else "") if x else "-")
            if x:
                csv_rows.append({"model": m["name"], "label": m["label"], "metric": k, "description": lab, "value": x[1], "unit": x[2], "detail": x[3]})
        deltas = []
        for v in vals[1:]:
            if v is None or vals[0] is None:
                deltas.append("-")
            elif k in ("humaneval", "gsm8k", "contest", "same_top"):
                deltas.append(f"{v - vals[0]:+.1f} pts")
            elif vals[0]:
                deltas.append(f"{100 * (v / vals[0] - 1):+.1f}%" if k != "ppl" or True else "")
        lines.append(f"| {lab} | " + " | ".join(cells) + "".join(f" | {d}" for d in deltas) + " |")
    # paired comparisons: is a difference in scores more than chance?
    notes = []
    for test in ("humaneval", "gsm8k", "contest"):
        a = (res["results"].get(base, {}).get(test) or {}).get("ids")
        for m in models[1:]:
            b = (res["results"].get(m["name"], {}).get(test) or {}).get("ids")
            p = paired(a, b) if a and b else None
            if p:
                verdict = "within chance" if p["lo"] <= 0 <= p["hi"] else "outside chance"
                notes.append(f"- {test}: {m['name']} against {base} {p['diff_pts']:+.1f} points (95% {p['lo']:+.1f} to {p['hi']:+.1f}; "
                             f"{p['won']} right only on {m['name']}, {p['lost']} only on {base}), {verdict}.")
    if notes:
        lines += ["", "Paired, question by question:", *notes]
    lines += ["", "How to read it:",
              "- Generation is greedy, thinking off, the repo's 4 standard prompts, up to "
              f"{res['meta'].get('args', {}).get('gen_tokens')} tokens each. Client numbers include HTTP streaming; the engine-log row is the engine's own timing (the figure `ab.py` reports).",
              "- Prompt processing = prompt tokens / time to first token, on fresh text with a unique first line, so no cache helps.",
              "- Perplexity and KL come from llama.cpp's `llama-perplexity` on the GGUF file, the community-standard method. They measure the quantised weights, not Strata's kernels; the HumanEval and GSM8K rows go through the live Strata engine.",
              "- Each model writes its own text, and speculative drafting makes speed depend on that text, so speed differences mix engine speed with how predictable each model's output is."]
    for m in models:
        e = res["results"].get(m["name"], {}).get("errors")
        if e:
            lines.append(f"- Errors for {m['name']}: " + "; ".join(e))
    md = "\n".join(lines) + "\n"
    (outdir / "summary.md").write_text(md)
    with open(outdir / "results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["model", "label", "metric", "description", "value", "unit", "detail"])
        w.writeheader()
        w.writerows(csv_rows)
    side = ["# Sample answers, side by side", ""]
    smp = {m["name"]: json.loads((outdir / f"samples.{m['name']}.json").read_text()) for m in models if (outdir / f"samples.{m['name']}.json").exists()}
    if smp:
        for i, (kind, p) in enumerate(SAMPLES):
            side += [f"## {i + 1}. {kind}: {p.splitlines()[0]}", ""]
            for m in models:
                if m["name"] in smp and i < len(smp[m["name"]]):
                    s = smp[m["name"]][i]
                    side += [f"### {m['label']} ({s['tokens']} tokens" + (f", {s['tok_s']:.0f} tok/s)" if s.get("tok_s") else ")"), "", s["answer"].strip(), ""]
        (outdir / "samples.md").write_text("\n".join(side))
    return md


# ---------------------------------------------------------------------------------------------- run

def preflight(args, gpu: GPU, srv: Server) -> list[str]:
    msgs = []
    if gpu.dev is None:
        msgs.append("no amdgpu sysfs found: VRAM and power will be blank")
    else:
        b = [gpu.busy() for _ in range(10) if not time.sleep(0.3)]
        b = [x for x in b if x is not None]
        if b and st.mean(b) > 15:
            msgs.append(f"GPU is {st.mean(b):.0f}% busy before the run: something else is using it (HANDOVER.md: only one job on the card at a time)")
    try:
        la = os.getloadavg()[0]
        if la > (os.cpu_count() or 4) * 0.3:
            msgs.append(f"CPU load average is {la:.1f}: timings will be noisy (AGENT.md rule: time only on an idle PC)")
    except OSError:
        pass
    try:
        prof = subprocess.run(["powerprofilesctl", "get"], capture_output=True, text=True, timeout=5).stdout.strip()
        args._power = prof
    except Exception:
        args._power = "unknown"
    need = set(args.stages)
    if {"humaneval"} & need and args.exec == "docker" and not shutil.which("docker"):
        msgs.append("docker not found: use --exec local for HumanEval (runs model code directly, less safe)")
    if not args.no_switch and not args.dry_run:
        first = args.switch_cmd.split()[0].format(deploy=DEPLOY) if args.switch_cmd else ""
        if first and not Path(first).exists() and not shutil.which(first):
            msgs.append(f"switch command not found: {first} (set --switch-cmd, or use --no-switch)")
    return msgs


def save(res: dict, outdir: Path) -> None:
    tmp = outdir / "results.json.tmp"
    tmp.write_text(json.dumps(res, indent=1, default=str))
    tmp.replace(outdir / "results.json")


def run(args) -> int:
    models = json.loads(Path(args.models).read_text()) if args.models else DEFAULT_MODELS
    if args.only:
        models = [m for m in models if m["name"] in args.only.split(",")]
    args.stages = [s.strip() for s in args.stages.split(",") if s.strip()]
    if "kld" in args.stages and not args.kld_ref:
        raise SystemExit("stage kld needs --kld-ref /path/to/reference.gguf (for example the Q8_0 file)")
    key = None if args.no_key else (os.environ.get("STRATA_API_KEY") or api_key(Path(args.env_file)))
    srv = Server(args.url, key, thinking=args.thinking)
    gpu, elog = GPU(), EngineLog(Path(args.engine_log) if args.engine_log else None)
    server_stages = [s for s in ("speed", "humaneval", "gsm8k", "samples") if s in args.stages]
    visits = models + models[::-1] if args.abba and len(models) > 1 else list(models)
    if args.quick:
        args.reps, args.humaneval_n, args.gsm8k_n, args.ppl_chunks = min(args.reps, 2), args.humaneval_n or 40, min(args.gsm8k_n, 60), args.ppl_chunks or 60
    args._wikitext = None
    warn = preflight(args, gpu, srv)
    plan = [f"visit {i + 1}: {m['label']} (engine {m.get('engine')}): " + ", ".join(
        s for s in server_stages if s == "speed" or m not in visits[:i]) for i, m in enumerate(visits)]
    if {"ppl", "kld"} & set(args.stages):
        plan.append(f"then with the server stopped ({args.container}): " + ", ".join(s for s in ("ppl", "kld") if s in args.stages)
                    + " for " + ", ".join(m["name"] for m in models))
    plan.append(f"finally: restore engine {args.restore}" if args.restore and not args.no_switch else "finally: leave the engine as it is")
    print("Plan:\n  " + "\n  ".join(plan))
    for w in warn:
        print("WARNING:", w)
    if args.dry_run:
        print(f"API key: {'found' if key else 'not found'} ({args.env_file}); engine log: {elog.path or 'none'}; GPU: {gpu.dev or 'none'}")
        for m in models:
            if {"ppl", "kld"} & set(args.stages):
                try:
                    print(f"GGUF for {m['name']}: {gguf_path(m['gguf'])}")
                except FileNotFoundError as e:
                    print("WARNING:", e)
        return 0
    if warn and not args.yes and sys.stdin.isatty():
        if input("Carry on anyway? [y/N] ").strip().lower() != "y":
            return 1
    outdir = Path(args.out or REPO / "benchmarks/strata-bench/results" / time.strftime("%Y-%m-%d_%H%M%S"))
    outdir.mkdir(parents=True, exist_ok=True)
    # wikitext doubles as natural filler text for the prompt-processing test
    try:
        args._wikitext = str(wikitext(args.wikitext))
    except Exception as e:
        log(f"no wikitext ({e}); prompt tests use repeated text instead")
    res = {"meta": {"version": VERSION, "started": time.strftime("%Y-%m-%d %H:%M:%S %Z"), "host": f"{platform.node()} {platform.release()}",
                    "gpu": gpu.name(), "vram_total_gib": (gpu.vram_total() or 0) / 2**30, "power_profile": args._power,
                    "cpu": platform.processor() or platform.machine(), "warnings": warn,
                    "args": {k: v for k, v in vars(args).items() if not k.startswith("_")}},
           "models": [{k: v for k, v in m.items() if not k.startswith("_")} for m in models], "results": {m["name"]: {} for m in models}}
    if args._wikitext:
        res["meta"]["wikitext_sha256"] = sha256(Path(args._wikitext))
    proxy = None
    if args.dashd:
        proxy = dashd_proxy_start(args.url, args.dashd, args.dashd_exe)
        srv.via = "http://" + args.dashd
        res["meta"]["dashd_project"] = "strata-bench"
    eng = Engines(args, srv)
    old = signal.signal(signal.SIGTERM, lambda *a: (_ for _ in ()).throw(KeyboardInterrupt()))
    t_start = time.time()
    try:
        if server_stages:
            done = set()
            for i, m in enumerate(visits):
                r = res["results"][m["name"]]
                log(f"=== visit {i + 1}/{len(visits)}: {m['label']}")
                srv.tags = {"X-Dashd-Project": "strata-bench", "X-Dashd-Session": f"{outdir.name}-{m['name']}", "X-Dashd-Agent": "strata-bench"}
                try:
                    eng.switch(m)
                except Exception as e:
                    r.setdefault("errors", []).append(f"switch: {e}")
                    log(f"could not start {m['label']}: {e}")
                    continue
                r["load_s"] = m.get("_load_s")
                for s in server_stages:
                    if s != "speed" and m["name"] in done:
                        continue
                    log(f"--- {s}")
                    t0 = time.time()
                    try:
                        if s == "speed":
                            r.setdefault("speed", []).append(speed(srv, gpu, elog, args))
                        elif s == "humaneval":
                            r["humaneval"] = humaneval(srv, args, outdir, m["name"])
                        elif s == "gsm8k":
                            r["gsm8k"] = gsm8k(srv, args, outdir, m["name"])
                        elif s == "samples":
                            r["samples"] = samples(srv, args, outdir, m["name"])
                    except KeyboardInterrupt:
                        raise
                    except Exception as e:
                        r.setdefault("errors", []).append(f"{s}: {e}")
                        log(f"{s} failed for {m['name']}: {e}")
                    r.setdefault("stage_s", {})[s] = round(r.get("stage_s", {}).get(s, 0) + time.time() - t0)
                    save(res, outdir)
                done.add(m["name"])
        if {"ppl", "kld"} & set(args.stages):
            log(f"=== stopping {args.container} so llama.cpp has the card")
            eng.stop_container()
            try:
                for m in models:
                    for s, fn in (("ppl", ppl), ("kld", kld)):
                        if s in args.stages:
                            log(f"--- {s} {m['name']}")
                            try:
                                res["results"][m["name"]][s] = fn(m, args, outdir)
                            except KeyboardInterrupt:
                                raise
                            except Exception as e:
                                res["results"][m["name"]].setdefault("errors", []).append(f"{s}: {e}")
                                log(f"{s} failed for {m['name']}: {e}")
                            save(res, outdir)
            finally:
                with contextlib.suppress(Exception):
                    (outdir / "kld-base.bin").unlink()      # can be many GB
                eng.start_container()
    except KeyboardInterrupt:
        log("stopped by hand; restoring the live engine")
        res["meta"]["interrupted"] = True
    finally:
        signal.signal(signal.SIGTERM, old)
        with contextlib.suppress(Exception):
            eng.restore()
        res["meta"]["minutes"] = round((time.time() - t_start) / 60, 1)
        if args.dashd:
            res["dashd"] = dashd_pull("strata-bench", t_start)
            (outdir / "dashd.md").write_text(dashd_table(res["dashd"]))
        if proxy:
            proxy.terminate()
        save(res, outdir)
        md = report(res, outdir)
        print("\n" + md)
        log(f"results in {outdir}")
    return 0


# ---------------------------------------------------------------------------------------------- selftest

def selftest() -> int:
    assert extract_code("x\n```python\ndef f():\n    return 1\n```\nmore") == "def f():\n    return 1\n"
    assert extract_code("```python\ndef f():\n    return 2\n") == "def f():\n    return 2\n"
    p = {"prompt": "from typing import List\n\ndef add(a: int, b: int) -> int:\n    \"\"\"Add.\"\"\"\n", "entry_point": "add",
         "test": "def check(c):\n    assert c(1, 2) == 3\n"}
    for ans in ("```python\ndef add(a, b):\n    return a + b\n```", "    return a + b\n"):
        src = humaneval_program(p, ans)
        ns: dict = {}
        exec(compile(src, "t", "exec"), ns)          # raises if the program is broken
    assert gsm8k_answer("so 3 + 4 = 7\n#### 7") == "7"
    assert gsm8k_answer("total $1,234.\n#### $1,234") == "1234"
    assert gsm8k_answer("The answer is \\boxed{42}.") == "42"
    assert gsm8k_answer("it is 18 dollars.") == "18"
    assert same_number("18.0", "18") and not same_number("19", "18") and not same_number(None, "1")
    out = "[1]5.1234,[2]6.2345,\nFinal estimate: PPL = 6.1234 +/- 0.04567\n"
    assert PPL_RE.search(out).groups() == ("6.1234", "0.04567")
    k = "Mean    KLD:   0.151234 ±   0.001234\nSame top p: 86.912 ± 0.123 %\nMean    PPL(Q)/PPL(base):   1.034 ±   0.002\n"
    assert KLD_RE.search(k)[1] == "0.151234" and TOP_RE.search(k)[1] == "86.912" and DPPL_RE.search(k)[1] == "1.034"
    a, b = {"x": True, "y": False, "z": True}, {"x": True, "y": True, "z": False}
    assert paired(a, b)["won"] == 1 and paired(a, b)["lost"] == 1 and paired(a, b)["diff_pts"] == 0
    assert EngineLog.GEN.findall("x (12.3 tok/s), 512 generated in 1800 ms, drafts accepted 300 of 400")[0][:2] == ("512", "1800")
    assert len(filler(5000, "n", "abc " * 3000)) > 5000
    print("selftest passed")
    return 0


def add_run_args(r: argparse.ArgumentParser) -> None:
    """Options shared by `strata_bench.py run` and run_suite.py."""
    r.add_argument("--models", help="JSON list of models (see models.example.json); default: 2-bit v0.2.42g and 3-bit v0.2.42q3s")
    r.add_argument("--only", help="comma list of model names from the list to run")
    r.add_argument("--stages", default="speed,humaneval,gsm8k,samples,contest,ppl")
    r.add_argument("--quick", action="store_true", help="smaller everything (~30-40 min for two models): 2 reps, 40 HumanEval, 60 GSM8K, 60 ppl chunks")
    r.add_argument("--out", help="results folder (default: benchmarks/strata-bench/results/DATE_TIME)")
    r.add_argument("--url", default="http://127.0.0.1:8090")
    r.add_argument("--env-file", default=str(DEPLOY / ".env"), help="where API_KEY= is read from (or set STRATA_API_KEY)")
    r.add_argument("--no-key", action="store_true", help="server needs no key (e.g. a llama.cpp server)")
    r.add_argument("--switch-cmd", default=str(DEPLOY / "scripts/switch_engine.sh") + " {engine}",
                   help="shell command that makes the server run {engine}")
    r.add_argument("--no-switch", action="store_true", help="never switch engines; benchmark what runs now (use with --only)")
    r.add_argument("--restore", default=live_engine(), help="engine to leave running at the end (default: the live one; '' leaves the last one)")
    r.add_argument("--keep-power-profile", action="store_true", help="do not switch to the performance power profile during the run")
    r.add_argument("--container", default="strata-avalanche-strata-1", help="container stopped while llama.cpp measures perplexity")
    r.add_argument("--engine-log", default=str(REPO / "docker/strata-qwen4/data/run/engine.log"))
    r.add_argument("--no-abba", dest="abba", action="store_false", help="visit each model once instead of A B B A")
    r.add_argument("--reps", type=int, default=3)
    r.add_argument("--gen-tokens", type=int, default=512)
    r.add_argument("--pp-sizes", type=lambda s: [int(x) for x in s.split(",")], default=[512, 4096, 32768])
    r.add_argument("--thinking", action="store_true", help="thinking on for every request (slower; default off, like the repo's exams)")
    r.add_argument("--humaneval-n", type=int, default=0, help="first N problems only (default all 164)")
    r.add_argument("--gsm8k-n", type=int, default=250, help="seeded sample of the 1,319 test problems; 0 = all")
    r.add_argument("--code-tokens", type=int, default=1024)
    r.add_argument("--math-tokens", type=int, default=1024)
    r.add_argument("--contest-n", type=int, default=0, help="only N of the 47 contest problems, spread over the set")
    r.add_argument("--contest-tokens", type=int, default=0,
                   help="most tokens for one contest answer; 0 (default) sends no limit, as normal chat does: the rest of the context")
    r.add_argument("--sample-tokens", type=int, default=700)
    r.add_argument("--exec", choices=["docker", "local"], default="docker", help="where HumanEval answers run")
    r.add_argument("--wikitext", help="path to wiki.test.raw (default: downloaded once to ~/.cache/strata-bench)")
    r.add_argument("--ppl-ctx", type=int, default=512, help="context per chunk (512 is the usual llama.cpp setting)")
    r.add_argument("--ppl-chunks", type=int, default=0, help="0 = whole test set")
    r.add_argument("--threads", type=int, default=6)
    r.add_argument("--llama-perplexity", help="path to a local llama-perplexity binary instead of the Docker image")
    r.add_argument("--kld-ref", help="reference GGUF for stage kld, e.g. /mnt/storage/models/Q8_0/...-00001-of-....gguf")
    r.add_argument("--kld-ref-args", default="--cpu-moe", help="extra llama.cpp args for the reference (Q8_0 does not fit the card)")
    r.add_argument("--kld-chunks", type=int, default=40, help="the base file holds full logits: ~0.5 MB per token, so keep this small")
    r.add_argument("--dashd", nargs="?", const="127.0.0.1:8754", default="",
                   help="record every call in dashd: start `dashd proxy` on this address (default 127.0.0.1:8754) and send requests through it")
    r.add_argument("--dashd-exe", default="dashd")
    r.add_argument("--dry-run", action="store_true")
    r.add_argument("--yes", "-y", action="store_true", help="do not ask before carrying on past warnings")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run the benchmark")
    add_run_args(r)
    rp = sub.add_parser("report", help="rebuild summary.md / results.csv from a results folder")
    rp.add_argument("dir")
    sub.add_parser("selftest")
    a = ap.parse_args()
    if a.cmd == "selftest":
        return selftest()
    if a.cmd == "report":
        d = Path(a.dir)
        print(report(json.loads((d / "results.json").read_text()), d))
        return 0
    with performance_profile(not a.dry_run and not a.keep_power_profile):
        return run(a)


if __name__ == "__main__":
    sys.exit(main())
