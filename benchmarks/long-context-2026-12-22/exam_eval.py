#!/usr/bin/env python3
"""Quality loss on harder public tests, paired question by question.

mmlu   1,200 MMLU-Pro questions (10 options, 14 subjects, equal share each), one letter, no thinking
math   150 of the MATH-500 problems of levels 4-5, thinking on, at most 6,144 tokens
Usage: exam_eval.py run QUANT[+setting]        (GPU must be free: through run_clean.py)
       exam_eval.py serve LABEL PORT SECTION   (any OpenAI-style server without a key, e.g. llama.cpp)
       exam_eval.py report REF | selftest
"""
import json
import math
import os
import random
import re
import subprocess
import sys
import time
import urllib.request
from collections import defaultdict
from pathlib import Path

import code_eval as ce
import run_matrix as rm

OUT = rm.HERE / "exam_eval"
N = {"mmlu": 1200, "math": 150}


def questions(sec: str) -> list[dict]:
    rng = random.Random(20261225)
    if sec == "mmlu":
        by = defaultdict(list)
        for r in json.loads((rm.PROMPTS / "mmlu_pro.json").read_text()):
            by[r["category"]].append(r)
        pick = [r for c in sorted(by) for r in rng.sample(by[c], min(len(by[c]), N[sec] // len(by) + 1))][:N[sec]]
        return [{"id": str(r["question_id"]), "cat": r["category"], "gold": r["answer"], "prompt":
                 r["question"] + "\n\n" + "\n".join(f"{chr(65 + i)}. {o}" for i, o in enumerate(r["options"]))
                 + "\n\nReply with only the letter of the correct option."} for r in pick]
    rows = [json.loads(l) for l in (rm.PROMPTS / "math500.jsonl").open()]
    rows = rng.sample([r for r in rows if r["level"] >= 4], N[sec])
    return [{"id": r["unique_id"], "cat": f"level {r['level']}", "gold": r["answer"],
             "prompt": r["problem"] + "\n\nPut the final answer in \\boxed{}."} for r in rows]


def boxed(s: str) -> str:
    i = s.rfind("\\boxed{")
    if i < 0:
        return ""
    d, j = 1, i + 7
    while j < len(s) and d:
        d += (s[j] == "{") - (s[j] == "}")
        j += 1
    return s[i + 7:j - 1]


def norm(s: str) -> str:
    s = re.sub(r"\\(text|mathrm|mbox|textbf)\{([^{}]*)\}", r"\2", s)
    s = re.sub(r"\\[dt]frac", r"\\frac", s)
    s = re.sub(r"\\frac(\d)(\d)", r"\\frac{\1}{\2}", s)
    s = re.sub(r"\\left|\\right|\\[!,;: ]|\^\{?\\circ\}?|\\%|\\\$|\$|\s|(?<=\d),(?=\d{3}\b)", "", s)
    s = re.sub(r"^[a-zA-Z]=", "", s.rstrip("."))
    m = re.fullmatch(r"(-?)\\frac\{(-?[\d.]+)\}\{([\d.]+)\}", s) or re.fullmatch(r"(-?)(-?[\d.]+)/([\d.]+)", s)
    try:
        return f"{(-1 if m[1] else 1) * float(m[2]) / float(m[3]):.6g}" if m else f"{float(s):.6g}"
    except (ValueError, ZeroDivisionError):
        return s


def correct(sec: str, r: dict, text: str) -> bool:
    if sec == "mmlu":
        m = re.search(r"\b([A-J])\b", text)
        return bool(m) and m[1] == r["gold"]
    return norm(boxed(text)) == norm(r["gold"])


def exam(label: str, port: int, key: str, sections: list[str], until: float = 0.0) -> None:
    """`until` (a time): ask in a fixed random order and stop there, so that a part is a fair sample of the whole."""
    OUT.mkdir(exist_ok=True)
    for sec in sections:
        rows, t0, ask = [], time.time(), questions(sec)
        if until:
            random.Random(1).shuffle(ask)
        for r in ask:
            if until and time.time() > until:
                break
            body = {"model": "eval", "temperature": 0, "max_tokens": 8 if sec == "mmlu" else 6144,
                    "messages": [{"role": "user", "content": r["prompt"]}], "chat_template_kwargs": {"enable_thinking": sec == "math"}}
            req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", json.dumps(body).encode(),
                                         {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
            d = json.load(urllib.request.urlopen(req, timeout=1200))
            c = d["choices"][0]
            text = c["message"].get("content") or ""
            rows.append({"id": r["id"], "cat": r["cat"], "gold": r["gold"], "ok": correct(sec, r, text), "end": c["finish_reason"],
                         "tokens": d["usage"]["completion_tokens"], "text": text[-400:]})
        (OUT / f"{label}.{sec}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in rows))
        rm.log(f"exam_eval {label} {sec}: {sum(x['ok'] for x in rows)}/{len(rows)} in {time.time() - t0:.0f} s")


LLAMA = {"I2M+llama": "I2M", "Q4+q8llama": "Q8"}   # llama.cpp: the Q8_0 reference, and IQ2_M as the control for the change of engine
IMAGE, NAME = "ghcr.io/ggml-org/llama.cpp:server-vulkan", f"strata-exam-llama-{os.getpid()}"


def run_llama(q: str) -> None:
    """EXAM_MIN (minutes, default 60) of MMLU-Pro on llama.cpp; experts of the Q8_0 file stay in RAM."""
    d = Path("/mnt/storage/models/Q8_0") if LLAMA[q] == "Q8" else rm.model_dir(rm.QUANTS["I2M"])
    f = next(iter(sorted(d.glob("Qwen4-35B-A3B-Q8_0-00001-of-*.gguf" if LLAMA[q] == "Q8" else f"Qwen4-35B-A3B-{rm.QUANTS['I2M']}-00001-of-*.gguf"))))
    log = open(OUT / f"{q}.server.log", "w")
    subprocess.run(["docker", "run", "-d", "--rm", "--name", NAME, "--device", "/dev/dri", "-v", f"{f.resolve().parent}:/m:ro", "-v", "/mnt/storage/models:/mnt/storage/models:ro", "-p", f"127.0.0.1:{ce.PORT}:8080",
                    IMAGE, "-m", f"/m/{f.name}", "-ngl", "99", *(["--cpu-moe"] if LLAMA[q] == "Q8" else []), "-c", "8192", "-np", "1", "-t", "6",
                    "--jinja", "--host", "0.0.0.0", "--port", "8080"], check=True, stdout=log, stderr=log)
    tail = subprocess.Popen(["docker", "logs", "-f", NAME], stdout=log, stderr=log)
    try:
        for _ in range(180):   # up to 15 minutes to load
            time.sleep(5)
            if tail.poll() is not None:
                raise SystemExit(f"llama.cpp stopped: see {log.name}")
            try:
                if urllib.request.urlopen(f"http://127.0.0.1:{ce.PORT}/health", timeout=5).status == 200:
                    break
            except OSError:
                pass
        else:
            raise SystemExit("llama.cpp was not ready in 15 minutes")
        exam(q, ce.PORT, "none", ["mmlu"], time.time() + 60 * float(os.environ.get("EXAM_MIN", "60")))
    finally:
        subprocess.run(["docker", "stop", NAME], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def run(q: str) -> None:
    if q in LLAMA:
        return run_llama(q)
    ce.OUT.mkdir(exist_ok=True)
    srv, key = ce.start(q)
    try:
        ce.wait_ready(srv, q)
        exam(q, ce.PORT, key, list(N))
    finally:
        ce.stop(srv, q)


def report(ref: str) -> None:
    for sec in N:
        R = {p.name[:-len(f".{sec}.jsonl")]: {r["id"]: r for r in map(json.loads, p.open())} for p in sorted(OUT.glob(f"*.{sec}.jsonl"))}
        if ref not in R:
            continue
        for q, v in R.items():
            ids = [i for i in v if i in R[ref]]
            lost = sum(R[ref][i]["ok"] and not v[i]["ok"] for i in ids)
            won = sum(v[i]["ok"] and not R[ref][i]["ok"] for i in ids)
            d, se = (won - lost) / len(ids), math.sqrt(max(won + lost - (won - lost) ** 2 / len(ids), 0)) / len(ids)
            print(f"{sec}  {q:14} {100 * sum(v[i]['ok'] for i in ids) / len(ids):5.1f}% of {len(ids)}   against {ref}: {100 * d:+.1f} points "
                  f"(95% {100 * (d - 1.96 * se):+.1f} to {100 * (d + 1.96 * se):+.1f}; lost {lost}, won {won})   "
                  f"cut off {sum(x['end'] == 'length' for x in v.values()) if sec == 'math' else '-'}")


def selftest() -> None:
    assert boxed(r"so \boxed{\frac{1}{2}}.") == r"\frac{1}{2}"
    for a, b in ((r"\dfrac{1}{2}", "0.5"), (r"\left( 3, \frac{\pi}{2} \right)", r"(3,\frac{\pi}{2})"), (r"90^\circ", "90"),
                 (r"\text{Evelyn}", "Evelyn"), ("10,080", "10080"), ("x=5", "5"), (r"-\frac{3}{4}", "-3/4"), (r"\frac43", r"\frac{4}{3}")):
        assert norm(a) == norm(b), (a, b, norm(a), norm(b))
    assert norm("(1,2)") != norm("(2,1)") and norm("3") != norm("30")
    for sec in N:
        q = questions(sec)
        assert len(q) == N[sec] and len({r["id"] for r in q}) == N[sec] and q == questions(sec)
        print(sec, len(q), "questions, prompt characters: median", sorted(len(r["prompt"]) for r in q)[len(q) // 2])


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["run"] and len(a) == 2:
        run(a[1])
    elif a[:1] == ["serve"] and len(a) == 4:
        exam(a[1], int(a[2]), "none", [a[3]])
    elif a[:1] == ["report"] and len(a) == 2:
        report(a[1])
    else:
        selftest() if a == ["selftest"] else sys.exit(__doc__)
