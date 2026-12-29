#!/usr/bin/env python3
"""gfx1201 megakernel grid probe: is the RDNA4 slowness a grid-sizing bug?

Background: the flags A/B window (F_ rows) showed STRATA_MEGAKERNEL=1 net-negative on gfx1201 —
2 of 4 reps cratered to 21-28 t/s with 80-110 ms rings (one tripped the 1.5 s spin guard at
phase 2, one ran slow the whole time without tripping it), while the other two posted the
window's best rings (12.5-13.2 ms).  The megakernel sizes its persistent grid from
hipOccupancyMaxActiveBlocksPerMultiprocessor + an RDNA3-era reservation rule
(rdna3_wddm_guard.hpp, documented for gfx1100..gfx1151 only); if that sizing is wrong for
RDNA4's occupancy behaviour the device-side phase barriers thrash or spin.

The host fork now honours STRATA_MK_GRID (the MkGdnArgs.grid diagnostic field existed but
nothing set it) and prints a one-shot "grid sizing" line with CUs / occupancy / safe grid.
This window sweeps the grid and compares against a base control:

  base        control, no megakernel
  mkdef x2    megakernel at the computed grid (the sizing line shows what it computed)
  mk48/32/16  megakernel forced to 48 / 32 / 16 blocks

Decision rule: a forced grid with rings < ~15 ms and decode > ~120 t/s and no guard trip
-> the sizing constant is the bug; follow up with 4 reps + a QFUSE combo window.
All grids catastrophic -> the kernel is architecturally wrong for RDNA4; close the thread
and raise the data upstream.

~6 runs x ~3 min = ~20 min container-down.  Same kill-safety as run_flags.py: abort marker
(probe_abort), fuse pid (probe_fuse.pid), detached watchdog that restarts the container and
kills orphaned engines if this script dies, resume by label (skips anything already in
results.jsonl), avalanche-tree-quiet and binary-present preflight.

Usage:
  run_probe.py [--at EPOCH] [--check]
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
# window's parent is run_probe.py, so repoint it before any --watchdog child can act on it.
def _win_alive(pid: int) -> bool:
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return b"run_probe" in f.read()
    except OSError:
        return False


rf._win_alive = _win_alive

ABORT = HERE / "probe_abort"
FUSE_PID = HERE / "probe_fuse.pid"
LABEL_PREFIX = "P_Q3_128k"

MK = {"STRATA_MEGAKERNEL": "1"}
TODO = [
    ("base_r1", {}),
    ("mkdef_r1", dict(MK)),
    ("mkdef_r2", dict(MK)),
    ("mk48_r1", {**MK, "STRATA_MK_GRID": "48"}),
    ("mk32_r1", {**MK, "STRATA_MK_GRID": "32"}),
    ("mk16_r1", {**MK, "STRATA_MK_GRID": "16"}),
]


def wlog(msg: str) -> None:
    rm.log(f"probe: {msg}")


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
        print(f"CHECK: {len(todo)} runs to go ({n_done} P_ labels already done); {len(TODO)} configs")
        preset_env = rm.BASE["Q3"]["env"]
        for label, cfg in todo:
            delta = {k: v for k, v in cfg["env"].items() if k not in preset_env or preset_env[k] != v}
            print(f"  {label:28s} delta={delta}")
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
        wlog(f"GPU free; running {len(todo)} grid-probe runs")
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