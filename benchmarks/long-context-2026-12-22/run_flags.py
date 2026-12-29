#!/usr/bin/env python3
"""Dispatch-idle A/B window: launch-count flags on the Q3 128k case, interleaved with a base control.

Next step #2 from reports/learnings-and-next-steps-2026-12-23.md: the rocprofv3 trace showed steady decode
at 74% GPU busy with the idle dominated by ~1,600 sub-10us inter-kernel gaps per round (dispatch/node
overhead, ~2.4us per dependent kernel node in a gfx1201 graph per verify.cpp).  This window A/Bs the
engine's launch-count-reducing switches against the benchmark baseline (run_matrix.COMMON_ENV + the Q3
champion preset), 4 reps each, interleaved so drift hits every config alike.

Configs (all on Q3 128k, the traced case; env deltas to the base variant):
  base    COMMON_ENV + preset env as-is               (control)
  nowin   + STRATA_ROUTE_WIN=0                        (how much of the baseline IS route-win: the container
                                                       stack does not set it, the harness has always forced it)
  mk      + STRATA_MEGAKERNEL=1                       (per-layer persistent GDN dense chain, RDNA3/4;
                                                       collapses quant+qkv/z+conv+norm+recurrence+outproj)
  qf      + STRATA_QFUSE=1                            (activation q8_1 images written by their producers:
                                                       removes the standalone quantize launches, ~89/round in trace)
  lf      + STRATA_LFUSE=1                            (fewer launches around the shared expert and the KV append)
  oc      + STRATA_ONE_TOKEN_COMMIT=1                 (one-token window advances sequence state itself: no
                                                       commit graph after it; HIP opt-in)

Order: each rep runs base first, then the five configs rotated, so position effects average out.
~24 runs x ~2.3 min = ~55-60 min container-down.

Same kill-safety as run_window.py / run_matrix.py: abort marker (flags_abort), fuse pid (flags_fuse.pid),
detached watchdog that restarts the container and kills orphaned engines if this script dies, resume by
label (skips anything already in results.jsonl), avalanche-tree-quiet and binary-present preflight.

Usage:
  run_flags.py [--at EPOCH] [--check]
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
import run_matrix as rm  # same folder: logging, guards, case builder and runner

ABORT = HERE / "flags_abort"
FUSE_PID = HERE / "flags_fuse.pid"
LABEL_PREFIX = "F_Q3_128k"
REPS = 4

# (config name, env delta on top of the base Q3 variant); order within a rep is rotated per rep
CONFIGS = [
    ("base", {}),
    ("nowin", {"STRATA_ROUTE_WIN": "0"}),
    ("mk", {"STRATA_MEGAKERNEL": "1"}),
    ("qf", {"STRATA_QFUSE": "1"}),
    ("lf", {"STRATA_LFUSE": "1"}),
    ("oc", {"STRATA_ONE_TOKEN_COMMIT": "1"}),
]


def wlog(msg: str) -> None:
    rm.log(f"flags: {msg}")


def _term(signum, frame) -> None:
    raise KeyboardInterrupt


def _win_alive(pid: int) -> bool:
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return b"run_flags" in f.read()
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


def build_todo():
    """[(label, cfg), ...] in run order, minus labels already in results.jsonl."""
    done = set()
    if rm.RESULTS.exists():
        done = {json.loads(l)["label"] for l in rm.RESULTS.read_text().splitlines() if l.strip()}
    todo = []
    for i in range(1, REPS + 1):
        # base first as the rep's control, then the five configs rotated by rep index
        order = [CONFIGS[0]] + [CONFIGS[1 + (j + i) % len(CONFIGS[1:])] for j in range(len(CONFIGS) - 1)]
        for name, delta in order:
            label = f"{LABEL_PREFIX}_{name}_r{i}"
            if label not in done:
                todo.append((label, rm.variant("Q3", env=delta)))
    return todo, done


def preflight(todo) -> None:
    if ABORT.exists():
        wlog("abort marker present; exiting without touching the container")
        sys.exit(0)
    quiet_for = time.time() - rm.avalanche_last_change()
    if quiet_for < rm.QUIET_S:
        wlog(f"avalanche tree changed {quiet_for / 60:.1f} min ago (< {rm.QUIET_S // 60} min); "
             "aborting so we do not benchmark a mid-build binary")
        sys.exit(2)
    if not Path(rm.STRATA_BIN).exists():
        wlog(f"engine binary missing: {rm.STRATA_BIN}; aborting")
        sys.exit(2)
    wlog(f"preflight ok: {len(todo)} runs to go; container_running={rm._container_running(rm.COMPOSE_DIR)}")


def main() -> None:
    signal.signal(signal.SIGTERM, _term)
    args = sys.argv[1:]
    if len(args) >= 3 and args[0] == "--watchdog":
        watchdog(int(args[1]), Path(args[2]))
        return
    todo, done = build_todo()
    if "--check" in args:
        n_done = sum(1 for l in done if l.startswith(LABEL_PREFIX))
        print(f"CHECK: {len(todo)} runs to go ({n_done} F_ labels already done); {REPS} reps x {len(CONFIGS)} configs")
        preset_env = rm.BASE["Q3"]["env"]
        for label, cfg in todo[:8]:
            delta = {k: v for k, v in cfg["env"].items() if k not in preset_env or preset_env[k] != v}
            flat = {k: v for k, v in cfg.items() if k in ("spec", "kv", "kv_res", "reserve", "pcie")}
            print(f"  {label:28s} delta={delta}  preset={flat}")
        print(f"CHECK: abort={ABORT.exists()} fuse_pid={FUSE_PID.exists()} binary={Path(rm.STRATA_BIN).exists()} "
              f"compose_dir={rm.COMPOSE_DIR} quiet_min={(time.time() - rm.avalanche_last_change()) / 60:.0f}")
        return
    at = float(args[args.index("--at") + 1]) if "--at" in args else None
    FUSE_PID.write_text(str(os.getpid()) + "\n")
    if at is not None:
        wait_until(at)
    preflight(todo)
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
        wlog(f"GPU free; running {len(todo)} A/B runs")
        for label, cfg in todo:
            if ABORT.exists():
                wlog("abort marker seen between runs; stopping here and restarting the container")
                break
            rm.run_case(label, "Q3", 128, cfg)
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
