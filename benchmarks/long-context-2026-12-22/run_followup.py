#!/usr/bin/env python3
"""Megakernel follow-up window: do the grid-fixed contenders beat the shipped flags?

The grid probe (P_ rows) established that the megakernel's RDNA3-era sizing misfires on
gfx1201 — the query reports 32 CUs on a 64-CU Navi 48, the default 90-block grid stalled
the spin guard in 3 of 6 runs across two windows, and forcing the grid down improved
monotonically (mk32: rings 13.53 ms, matching QFUSE's 13.66 from a clean window; mk16:
121.5 t/s).  But that window's base control drew a bad speculation sample (66.3 t/s), so
the contenders' absolutes are not yet comparable to a clean window.

This window reruns fresh controls and the two contenders with reps, plus the QFUSE combo
(QFUSE makes the megakernel skip its quant phase — diag bit 32 — and the two were never
tested together; mk r4 in the flags window posted the lowest rings ever measured):

  base_r1          control, no flags            (fresh: P-window base was a bad draw)
  mk32_r1/r2       STRATA_MEGAKERNEL=1 + grid 32
  mk16_r1/r2       STRATA_MK_GRID=16
  qf_r1            control, STRATA_QFUSE=1      (the shipped champion config)
  mk32qf_r1        grid 32 + QFUSE
  mk16qf_r1        grid 16 + QFUSE

Decision rule: a contender needs decode >= qf_r1 and rings <= ~14 ms over its reps to be
considered for production (on top of ROUTE_WIN, already shipped).  If the combos win,
bitwise parity (bench/check_parity.py in the fork) before any enable.

Also runs /tmp/opencode/cu_probe (compiled HIP device-property query) while the GPU is
free, for the upstream bug report: what the runtime reports for a 64-CU Navi 48.

~8 runs x ~3 min = ~25-30 min container-down.  Same kill-safety as run_flags.py: abort
marker (fu_abort), fuse pid (fu_fuse.pid), detached watchdog, resume by label,
avalanche-tree-quiet and binary-present preflight.

Usage:
  run_followup.py [--at EPOCH] [--check]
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
import run_matrix as rm
import run_flags as rf

# The shared watchdog in run_flags watches for "run_flags" in the parent cmdline; this
# window's parent is run_followup.py, so repoint it before any --watchdog child acts.
def _win_alive(pid: int) -> bool:
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return b"run_followup" in f.read()
    except OSError:
        return False


rf._win_alive = _win_alive

ABORT = HERE / "fu_abort"
FUSE_PID = HERE / "fu_fuse.pid"
LABEL_PREFIX = "FU_Q3_128k"
CU_PROBE = Path("/tmp/opencode/cu_probe")

MK = {"STRATA_MEGAKERNEL": "1"}
QF = {"STRATA_QFUSE": "1"}
TODO = [
    ("base_r1", {}),
    ("mk32_r1", {**MK, "STRATA_MK_GRID": "32"}),
    ("mk16_r1", {**MK, "STRATA_MK_GRID": "16"}),
    ("qf_r1", dict(QF)),
    ("mk32_r2", {**MK, "STRATA_MK_GRID": "32"}),
    ("mk16_r2", {**MK, "STRATA_MK_GRID": "16"}),
    ("mk32qf_r1", {**MK, **QF, "STRATA_MK_GRID": "32"}),
    ("mk16qf_r1", {**MK, **QF, "STRATA_MK_GRID": "16"}),
]


def wlog(msg: str) -> None:
    rm.log(f"followup: {msg}")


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
    for name, delta in TODO:
        label = f"{LABEL_PREFIX}_{name}"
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
    signal.signal(signal.SIGTERM, rf._term)
    args = sys.argv[1:]
    if len(args) >= 3 and args[0] == "--watchdog":
        rf.watchdog(int(args[1]), Path(args[2]))
        return
    todo, done = build_todo()
    if "--check" in args:
        n_done = sum(1 for l in done if l.startswith(LABEL_PREFIX))
        print(f"CHECK: {len(todo)} runs to go ({n_done} FU_ labels already done); {len(TODO)} configs")
        preset_env = rm.BASE["Q3"]["env"]
        for label, cfg in todo:
            delta = {k: v for k, v in cfg["env"].items() if k not in preset_env or preset_env[k] != v}
            print(f"  {label:28s} delta={delta}")
        print(f"CHECK: abort={ABORT.exists()} fuse_pid={FUSE_PID.exists()} binary={Path(rm.STRATA_BIN).exists()} "
              f"cu_probe={CU_PROBE.exists()} compose_dir={rm.COMPOSE_DIR} "
              f"quiet_min={(time.time() - rm.avalanche_last_change()) / 60:.0f}")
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
        wlog("GPU free; running the CU probe, then 8 follow-up runs")
        if CU_PROBE.exists():
            out = HERE / "raw" / "FU_cu_probe.txt"
            r = subprocess.run([str(CU_PROBE)], capture_output=True, text=True, timeout=60)
            out.write_text(r.stdout + r.stderr)
            wlog(f"CU probe: {r.stdout.strip().splitlines()[-2] if r.stdout else 'no output'}")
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