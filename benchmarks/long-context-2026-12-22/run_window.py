#!/usr/bin/env python3
"""Unattended confirmation window: 12 confirmation cases + a rocprofv3 trace of the Q3 128k case,
in a single container-down period, with the same kill-safety as run_matrix.py.

Usage:
  run_window.py [--at EPOCH] [--check]        # the window itself
  run_window.py --watchdog PID COMPOSE_DIR    # internal, detached watchdog

Order of operations:
  0. abort marker + "avalanche tree quiet" guard (before anything is stopped)
  1. stop the live strata container; wait for the VRAM to drain
  2. confirmation cases from C_confirm.json via run_matrix.run_case (appends results.jsonl + raw/)
  3. trace: the exact A_Q3_base_128k engine command under rocprofv3 (kernel + memory-copy traces),
     trying csv, then rocpd (+ rocpd2csv), then json; first attempt with usable output wins
  4. start the container again in a finally block; a detached watchdog covers any death of this script

Cancelling before the fire time: touch window_abort (next to this file), or kill the pid in window_fuse.pid.
Cancelling after the stop phase began: pkill -f run_window.py -- the watchdog restarts the container
(and kills orphaned host engines first) within ~35 s.
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_matrix as rm  # same folder: reuse logging, guards, case builder and runner

ABORT = HERE / "window_abort"
FUSE_PID = HERE / "window_fuse.pid"
TRACE_DIR = HERE / "trace"
TRACE_LABEL = "TRACE_Q3_base_128k"
TRACE_TIMEOUT_S = 2100
TRACE_MIN_BYTES = 10_000


def wlog(msg: str) -> None:
    rm.log(f"window: {msg}")


def _term(signum, frame) -> None:
    raise KeyboardInterrupt


def _win_alive(pid: int) -> bool:
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return b"run_window" in f.read()
    except OSError:
        return False


def start_watchdog() -> None:
    if os.environ.get("STRATA_WINDOW_WATCHDOG"):
        return
    subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), "--watchdog", str(os.getpid()), str(rm.COMPOSE_DIR)],
        env=dict(os.environ, STRATA_WINDOW_WATCHDOG="1"),
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def watchdog(parent_pid: int, compose_dir: Path) -> None:
    while _win_alive(parent_pid):
        time.sleep(30)
    if rm._container_running(compose_dir):
        wlog(f"watchdog: window script (pid {parent_pid}) is gone; container already running")
        return
    # the container is down and this script died: kill any orphaned host engines first, then restart
    for entry in rm.foreign_engines():
        pid = int(entry.split()[0])
        wlog(f"watchdog: killing orphaned engine {entry}")
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    if rm.foreign_engines():
        time.sleep(5)
    wlog("watchdog: restarting the container")
    subprocess.run(["docker", "compose", "start", "strata"], cwd=compose_dir, check=False)


def wait_until(at: float) -> None:
    while time.time() < at:
        if ABORT.exists():
            wlog("abort marker present before the scheduled fire time; exiting without touching the container")
            sys.exit(0)
        time.sleep(5)


def load_cases():
    raw = json.loads((HERE / "C_confirm.json").read_text())
    cases = [(c["label"], c["quant"], c["ctx_k"], rm.variant(c["quant"], **c.get("cfg", {}))) for c in raw]
    done = set()
    if rm.RESULTS.exists():
        done = {json.loads(l)["label"] for l in rm.RESULTS.read_text().splitlines() if l.strip()}
    return [c for c in cases if c[0] not in done], cases, done


def trace_done() -> bool:
    return TRACE_DIR.exists() and any(
        f.is_file() and f.stat().st_size > TRACE_MIN_BYTES for f in TRACE_DIR.rglob("*")
    )


def preflight(todo, cases, done) -> None:
    if ABORT.exists():
        wlog("abort marker present; exiting without touching the container")
        sys.exit(0)
    if not todo and trace_done():
        wlog("confirmation cases and trace output all present; nothing to do")
        sys.exit(0)
    quiet_for = time.time() - rm.avalanche_last_change()
    if quiet_for < rm.QUIET_S:
        wlog(f"avalanche tree changed {quiet_for / 60:.1f} min ago (< {rm.QUIET_S // 60} min); "
             "aborting so we do not benchmark a mid-build binary")
        sys.exit(2)
    if not Path(rm.STRATA_BIN).exists():
        wlog(f"engine binary missing: {rm.STRATA_BIN}; aborting")
        sys.exit(2)
    wlog(f"preflight ok: {len(todo)}/{len(cases)} cases to run ({len(done)} labels already done); "
         f"container_running={rm._container_running(rm.COMPOSE_DIR)}")


def build_trace_cmd(fmt: list[str], outdir: Path) -> tuple[list[str], dict]:
    cmd, env = rm.build_cmd("Q3", 128, rm.variant("Q3"))
    wrapped = ["rocprofv3", "--kernel-trace", "--memory-copy-trace", *fmt, "-d", str(outdir), "--", *cmd]
    return wrapped, env


def convert_rocpd(files: list[Path]) -> None:
    for f in files:
        if "rocmprof" in f.name or f.suffix == ".json":
            r = subprocess.run(["rocpd2csv", "-i", str(f), "-d", str(f.parent)],
                               capture_output=True, text=True)
            wlog(f"rocpd2csv {f.name}: rc={r.returncode} {(r.stderr or r.stdout).strip()[:200]}")


def summarize_trace(files: list[Path]) -> None:
    for f in sorted(files):
        size = f.stat().st_size
        lines = -1
        if size < 2**30:
            try:
                with f.open("rb") as fh:
                    lines = sum(1 for _ in fh)
            except OSError:
                pass
        wlog(f"trace output {f.relative_to(HERE)}: {size / 2**20:.1f} MiB, {lines} lines")
    raw = rm.RAW / f"{TRACE_LABEL}.txt"
    if raw.exists():
        for line in raw.read_text(errors="replace").splitlines():
            if "decode waited" in line or ("speculation" in line and "rounds" in line):
                wlog(f"traced engine self-report: {line.strip()[:220]}")


def run_trace() -> None:
    attempts = [
        ("csv", ["--output-format", "csv"]),
        ("rocpd", ["--output-format", "rocpd"]),
        ("json", ["--output-format", "json"]),
    ]
    for name, fmt in attempts:
        if ABORT.exists():
            wlog("abort marker before a trace attempt; skipping the remaining attempts")
            return
        outdir = TRACE_DIR / name
        outdir.mkdir(parents=True, exist_ok=True)
        cmd, env = build_trace_cmd(fmt, outdir)
        wlog(f"trace attempt {name}: rocprofv3 --kernel-trace --memory-copy-trace {' '.join(fmt)} "
             f"-d {outdir} -- <A_Q3_base_128k engine command>")
        t0 = time.time()
        try:
            p = subprocess.Popen(cmd, env=env, cwd=str(HERE), stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, start_new_session=True)
            try:
                out, _ = p.communicate(timeout=TRACE_TIMEOUT_S)
                rc = p.returncode
            except subprocess.TimeoutExpired:
                os.killpg(os.getpgid(p.pid), signal.SIGKILL)
                out, _ = p.communicate()
                rc, out = -9, (out or "") + "\nTIMEOUT"
        except OSError as e:
            wlog(f"trace attempt {name} failed to launch: {e}")
            continue
        wall = round(time.time() - t0, 1)
        (rm.RAW / f"{TRACE_LABEL}.txt").write_text(" ".join(cmd) + "\n\n" + out)
        big = [f for f in outdir.rglob("*") if f.is_file() and f.stat().st_size > TRACE_MIN_BYTES]
        gib = sum(f.stat().st_size for f in big) / 2**20
        wlog(f"trace attempt {name}: rc={rc} wall={wall}s engine_output={len(out)} chars "
             f"output_files={len(big)} ({gib:.1f} MiB)")
        if rc == 0 and big:
            if name == "rocpd":
                convert_rocpd(big)
            summarize_trace(big)
            return
        if rc != 0 and "not found" in (out or "").lower():
            wlog("rocprofv3 not available; skipping the remaining attempts")
            return
    wlog("trace: every attempt produced no usable output; see the lines above")


def main() -> None:
    signal.signal(signal.SIGTERM, _term)
    args = sys.argv[1:]
    if len(args) >= 3 and args[0] == "--watchdog":
        watchdog(int(args[1]), Path(args[2]))
        return
    if "--check" in args:
        todo, cases, done = load_cases()
        print(f"CHECK: {len(todo)}/{len(cases)} cases to run; {len(done)} labels already in results.jsonl")
        for lab, q, k, cfg in todo:
            flat = {kk: vv for kk, vv in cfg.items() if kk != "env"}
            print(f"  {lab:22s} {q} {k:>3d}k  cfg={flat}  env={cfg['env']}")
        cmd, _ = build_trace_cmd(["--output-format", "csv"], TRACE_DIR / "csv")
        print(f"CHECK: trace wraps the A_Q3_base_128k command: {' '.join(cmd[:7])} ... {' '.join(cmd[-4:])}")
        print(f"CHECK: abort_marker={ABORT.exists()} trace_done={trace_done()} "
              f"binary_exists={Path(rm.STRATA_BIN).exists()} compose_dir={rm.COMPOSE_DIR}")
        return
    at = float(args[args.index("--at") + 1]) if "--at" in args else None
    todo, cases, done = load_cases()
    FUSE_PID.write_text(str(os.getpid()) + "\n")
    if at is not None:
        wait_until(at)
    preflight(todo, cases, done)
    TRACE_DIR.mkdir(exist_ok=True)
    start_watchdog()  # before the stop: a kill from here on is still recoverable
    wlog("stopping the live strata container")
    subprocess.run(["docker", "compose", "stop", "strata"], cwd=rm.COMPOSE_DIR, check=False)
    try:
        t0 = time.time()
        while not rm.gpu_free() and time.time() - t0 < 300:
            time.sleep(5)
        if not rm.gpu_free():
            wlog("GPU still busy 5 min after the stop; waiting for quiet")
            rm.wait_until_quiet(first=False)
        wlog(f"GPU free; running {len(todo)} confirmation cases, then the trace")
        for c in todo:
            rm.run_case(*c)
        run_trace()
    except KeyboardInterrupt:
        wlog("interrupted; restarting the container")
    finally:
        wlog("starting the live strata container again")
        subprocess.run(["docker", "compose", "start", "strata"], cwd=rm.COMPOSE_DIR, check=False)
        wlog("window complete")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        wlog("terminated by signal before the stop phase; container untouched")
        sys.exit(0)