#!/usr/bin/env python3
"""camera_run.py: a short benchmark to run on camera (about a minute per engine).

Streams one answer from the live server so viewers watch the text arrive, with a live tok/s counter, then prints a
summary box: tokens, generation tok/s (client, and the engine's own if its log is readable), time to first token,
VRAM and board power. Requests go through dashd proxy when it is running, so the run shows up in dashd too.

  python3 camera_run.py                          whatever engine is live now (normally the 2-bit v0.2.42g)
  python3 camera_run.py --engine v0.2.42q3s      switch to the 3-bit engine first (about a minute to load)
  python3 camera_run.py --both                   2-bit, then 3-bit, then back to 2-bit, same prompt, side-by-side box
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import strata_bench as sb  # noqa: E402

PROMPT = "Write a Python function that checks whether a Sudoku grid is valid, with three short tests. Then explain it in two sentences."


def stream(srv: sb.Server, prompt: str, max_tokens: int, show: bool = True) -> dict:
    body = {"model": srv.model, "temperature": 0, "max_tokens": max_tokens, "stream": True,
            "stream_options": {"include_usage": True}, "messages": [{"role": "user", "content": prompt}],
            "chat_template_kwargs": {"enable_thinking": False}}
    t0 = time.perf_counter()
    r = urllib.request.urlopen(srv._req("/v1/chat/completions", body), timeout=600)
    first, n, usage, last_shown = None, 0, {}, 0.0
    for raw in r:
        line = raw.decode("utf-8", "replace").strip()
        if not line.startswith("data:") or line[5:].strip() == "[DONE]":
            continue
        try:
            d = json.loads(line[5:])
        except json.JSONDecodeError:
            continue
        usage = d.get("usage") or usage
        for c in d.get("choices") or []:
            piece = (c.get("delta") or {}).get("content") or ""
            if piece:
                now = time.perf_counter()
                first = first or now
                n += 1
                if show:
                    sys.stdout.write(piece)
                    if now - last_shown > 0.5 and now > first:      # live counter in the terminal title bar
                        sys.stdout.write(f"\x1b]0;{n / (now - first):.0f} tok/s\x07")
                        last_shown = now
                    sys.stdout.flush()
    t1 = time.perf_counter()
    toks = usage.get("completion_tokens") or n
    return {"tokens": toks, "ttft_ms": (first - t0) * 1e3 if first else None,
            "tok_s": (toks - 1) / (t1 - first) if first and t1 > first and toks > 1 else None}


def one(srv, gpu, elog, prompt, n, label) -> dict:
    print(f"\n\x1b[1m=== {label} ===\x1b[0m\n")
    pos = elog.mark()
    with sb.Sampler(gpu) as s:
        r = stream(srv, prompt, n)
    e = elog.since(pos) or {}
    r.update(s.summary(), engine_tok_s=e.get("gen_tok_s"), label=label)
    print()
    return r


def box(rows: list[dict]) -> None:
    lines = [("", [r["label"] for r in rows]),
             ("Generation, engine (tok/s)", [sb.fmt(r.get("engine_tok_s"), "tok/s") for r in rows]),
             ("Generation, measured here (tok/s)", [sb.fmt(r.get("tok_s"), "tok/s") for r in rows]),
             ("Time to first token (ms)", [sb.fmt(r.get("ttft_ms"), "ms") for r in rows]),
             ("Tokens written", [str(r.get("tokens")) for r in rows]),
             ("VRAM peak (GiB)", [sb.fmt(r.get("vram_peak_gib")) for r in rows]),
             ("Board power (W)", [sb.fmt(r.get("power_avg_w"), "W") for r in rows])]
    w0 = max(len(a) for a, _ in lines)
    ws = [max(len(v[i]) for _, v in lines) for i in range(len(rows))]
    bar = "+" + "-" * (w0 + 2) + "".join("+" + "-" * (w + 2) for w in ws) + "+"
    print("\n" + bar)
    for a, v in lines:
        print(f"| {a:<{w0}} " + "".join(f"| {x:>{w}} " for x, w in zip(v, ws)) + "|")
        if not a:
            print(bar)
    print(bar)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", help="switch to this engine first (scripts/switch_engine.sh NAME)")
    ap.add_argument("--both", action="store_true", help="2-bit then 3-bit, then switch back")
    ap.add_argument("--two-bit", default="v0.2.42g")
    ap.add_argument("--three-bit", default="v0.2.42q3s")
    ap.add_argument("--prompt", default=PROMPT)
    ap.add_argument("--tokens", type=int, default=600)
    ap.add_argument("--url", default="http://127.0.0.1:8090")
    ap.add_argument("--env-file", default=str(sb.DEPLOY / ".env"))
    ap.add_argument("--switch-cmd", default=str(sb.DEPLOY / "scripts/switch_engine.sh") + " {engine}")
    ap.add_argument("--engine-log", default=str(sb.REPO / "docker/strata-qwen4/data/run/engine.log"))
    ap.add_argument("--dashd", default="127.0.0.1:8754", help="dashd proxy address, used when it answers ('' to bypass)")
    ap.add_argument("--save", help="also write the numbers to this JSON file")
    a = ap.parse_args()
    srv = sb.Server(a.url, os.environ.get("STRATA_API_KEY") or sb.api_key(Path(a.env_file)))
    if a.dashd:
        try:
            urllib.request.urlopen(f"http://{a.dashd}/", timeout=2)
        except urllib.error.HTTPError:
            srv.via = f"http://{a.dashd}"       # it answered, with an error page: the proxy is up
        except OSError:
            pass
        else:
            srv.via = f"http://{a.dashd}"
    srv.tags = {"X-Dashd-Project": "strata-bench", "X-Dashd-Session": "camera-" + time.strftime("%Y%m%d-%H%M"), "X-Dashd-Agent": "strata-bench"}
    gpu, elog = sb.GPU(), sb.EngineLog(Path(a.engine_log))

    def switch(engine):
        print(f"(switching to {engine}, about a minute)", flush=True)
        subprocess.run(a.switch_cmd.format(engine=engine), shell=True, check=True)
        srv.wait()
        srv.chat("hi", 4, stream=False)

    rows = []
    if a.both:
        for eng, lab in ((a.two_bit, "2-bit"), (a.three_bit, "3-bit")):
            switch(eng)
            srv.model = f"qwen4-35b-a3b@camera-{lab}"
            rows.append(one(srv, gpu, elog, a.prompt, a.tokens, f"{lab} ({eng})"))
        switch(a.two_bit)
    else:
        if a.engine:
            switch(a.engine)
        srv.wait(120)
        srv.chat("hi", 4, stream=False)            # loads the model if it was unloaded, off camera
        rows.append(one(srv, gpu, elog, a.prompt, a.tokens, a.engine or "live engine"))
    box(rows)
    if srv.via:
        print(f"(recorded in dashd as session {srv.tags['X-Dashd-Session']})")
    if a.save:
        Path(a.save).write_text(json.dumps(rows, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
