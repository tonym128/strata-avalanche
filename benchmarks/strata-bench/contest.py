"""The `contest` stage: 47 ICPC-style problems from September-November 2026 (NWERC, UKIEPC, BAPC, DAPC), solved in C++ and
judged on the contests' official tests. Dataset: huggingface.co/datasets/xiaoyuanwang/fresh-contest-problems-2026
(CC BY-SA 4.0), published 2026-12-24, laid out like LiveCodeBench Pro; the prompt is LiveCodeBench Pro's.

One answer a problem, thinking on, the model's own recommended sampling. Every answer is saved as it arrives, so a stopped
run carries on. `python3 contest.py setup` downloads the data (0.5 GB) and builds the judge image.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REV = "c1fc77b9c54e7bc4f2ca733e9f8140fd92a41a23"
REPO = "xiaoyuanwang/fresh-contest-problems-2026"
DATA = Path(os.environ.get("STRATA_BENCH_CACHE", Path.home() / ".cache/strata-bench")) / "fresh-contests"
IMAGE = "strata-bench-judge:1"
PROMPT = ("\n        You are a competitive programmer. You will be given a problem statement, please implement solution "
          "in C++. The execution time and memory limit are also stated in the statement so be aware of the "
          "complexity of the program. Please wrap the code in ```cpp and ``` so that it is properly formatted.\n        ")
SAMPLING = {"temperature": 1.0, "top_p": 0.95, "top_k": 20}      # general.sampling.* in the GGUF


def setup() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(f"https://huggingface.co/api/datasets/{REPO}/tree/{REV}?recursive=true", timeout=60) as r:
        names = [x["path"] for x in json.load(r) if x["path"].endswith((".zip", ".parquet"))]

    def get(n):
        out = DATA / Path(n).name
        if not out.exists():
            tmp = out.with_suffix(".part")
            urllib.request.urlretrieve(f"https://huggingface.co/datasets/{REPO}/resolve/{REV}/{n}", tmp)
            tmp.rename(out)
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(get, names))
    subprocess.run(["docker", "build", "-t", IMAGE, "-"], check=True, text=True, input=
                   "FROM python:3.12-slim\nRUN apt-get update && apt-get install -y --no-install-recommends g++ "
                   "&& rm -rf /var/lib/apt/lists/*\nRUN pip install --no-cache-dir pyarrow\n")
    rows = subprocess.run(["docker", "run", "--rm", "--network", "none", "-v", f"{DATA}:/d:ro", IMAGE, "python", "-I", "-c",
                           "import pyarrow.parquet as p,json;[print(json.dumps(r,default=str)) for r in p.read_table('/d/test-00000-of-00001.parquet').to_pylist()]"],
                          check=True, capture_output=True, text=True).stdout
    (DATA / "problems.jsonl").write_text(rows)


def problems() -> list[dict]:
    f = DATA / "problems.jsonl"
    if not f.exists():
        setup()
    return [json.loads(x) for x in f.read_text().splitlines()]


WRAP = "I have thought about this long enough; time to give my answer."      # what Strata writes when it ends the thinking


def extract(text: str) -> str:
    """The last fenced block, as LiveCodeBench does."""
    b = re.findall(r"```(?:cpp|c\+\+|C\+\+|cc|c)?[ \t]*\n(.*?)```", text, re.S)
    return b[-1] if b else ""


def judge(sources: dict[str, str], workers: int = 4) -> dict[str, dict]:
    with tempfile.TemporaryDirectory(prefix="strata-bench-judge-") as t:
        for k, s in sources.items():
            (Path(t) / f"{k}.cpp").write_text(s)
        r = subprocess.run(["docker", "run", "--rm", "--network", "none", "--user", f"{os.getuid()}:{os.getgid()}", "--read-only",
                            "--tmpfs", "/tmp:size=3g,exec,mode=1777", "--memory", "12g", "--pids-limit", "256", "--cap-drop", "ALL",
                            "--security-opt", "no-new-privileges", "--ulimit", "stack=-1", "-v", f"{t}:/s:ro", "-v", f"{DATA}:/z:ro",
                            "-v", f"{HERE / 'contest_judge.py'}:/judge.py:ro", IMAGE, "python", "-I", "/judge.py", "/s", "/z", str(workers)],
                           capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"judge failed: {r.stderr[-500:]}")
    return {d["id"]: d for d in map(json.loads, r.stdout.splitlines())}


def run(srv, args, outdir: Path, name: str, log=print) -> dict:
    probs = problems()
    if args.contest_n:
        probs = probs[::max(1, len(probs) // args.contest_n)][:args.contest_n]
    f = outdir / f"contest.{name}.answers.jsonl"
    have = {r["id"]: r for r in map(json.loads, f.read_text().splitlines())} if f.exists() else {}
    for i, p in enumerate(probs):
        if p["problem_id"] in have:
            continue
        r = srv.chat(PROMPT + p["problem_statement"], args.contest_tokens, thinking=True, sampling=SAMPLING, timeout=3600)
        row = {"id": p["problem_id"], "difficulty": p["difficulty"], "answer": r["text"], "reasoning": r["reasoning"],
               "tokens": r["completion_tokens"], "finish": r["finish"], "seconds": round(r["total_s"], 1)}
        with open(f, "a") as fo:
            fo.write(json.dumps(row) + "\n")
        have[row["id"]] = row
        log(f"  contest {name}: {i + 1}/{len(probs)} {row['id']} {row['tokens']} tokens, {row['seconds']:.0f} s, {row['finish']}"
            + (" (thinking cut short)" if row["reasoning"].rstrip().endswith(WRAP) else ""))
    rows = [have[p["problem_id"]] for p in probs]
    v = judge({r["id"]: extract(r["answer"]) for r in rows if extract(r["answer"])})
    bad = [x for x in v.values() if x["verdict"].startswith("JUDGE ERROR")]
    if bad:
        raise RuntimeError(f"the judge itself failed on {len(bad)}: {bad[0]}")
    for r in rows:
        d = v.get(r["id"], {"ok": False, "verdict": "ran out of tokens" if r["finish"] == "length" else "no code in the answer"})
        r.update(ok=d["ok"], verdict=d["verdict"], tests=f"{d.get('passed', 0)}/{d.get('tests', '?')}")
    (outdir / f"contest.{name}.jsonl").write_text("".join(json.dumps({k: x for k, x in r.items() if k != "reasoning"}) + "\n" for r in rows))
    by = {}
    for r in rows:
        a = by.setdefault(r["difficulty"], [0, 0])
        a[0] += r["ok"]
        a[1] += 1
    return {"solved": sum(r["ok"] for r in rows), "total": len(rows), "by_difficulty": by, "tokens": sum(r["tokens"] for r in rows),
            "minutes": round(sum(r["seconds"] for r in rows) / 60, 1), "cut_off": sum(r["finish"] == "length" or r["reasoning"].rstrip().endswith(WRAP) for r in rows),
            "ids": {r["id"]: r["ok"] for r in rows}}


if __name__ == "__main__" and sys.argv[1:] == ["setup"]:
    setup()
    print(len(problems()), "problems ready in", DATA)
