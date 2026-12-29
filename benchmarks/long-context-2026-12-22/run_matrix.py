#!/usr/bin/env python3
"""Long-context Q3 vs Q4 matrix on the Avalanche build of Strata (RX 9070 XT).

1. Waits until no other Strata engine runs, the GPU is idle and ~/Projects/avalanche has been quiet for QUIET_S.
2. Stops the live strata container (it would load the model on any request), runs every case, and starts
   the container again on exit, whatever happens.
3. Before each case it re-checks that nothing else holds the GPU; if something does, it waits and then runs the case.

Usage: run_matrix.py STAGE   (STAGE = AB for the base grid + one-factor sweeps, or a JSON file of extra cases)
Results: results.jsonl (one row per case) and raw/<label>.txt next to this file.

Paths (all overridable with environment variables; the defaults are this machine's):
  STRATA_BIN          the engine binary to benchmark        (default $AVALANCHE_DIR/build/gfx1201/strata)
  AVALANCHE_DIR       the engine source tree, for the quiet check
  STRATA_COMPOSE_DIR  the docker folder of the live stack   (default /home/tonym/Projects/strata-avalanche)
  STRATA_DATA_DIR     host data dir of that stack           (default /home/tonym/Projects/strata/docker/strata-qwen4/data,
                      the folder the stack's compose mounts as /data; packs, mtp and the profile live there)
  STRATA_MODELS_DIR   where the model packs live            (default /mnt/storage/models)

Killing this script is safe: SIGTERM is handled like Ctrl-C (the container is restarted), and a detached
watchdog restarts the container if this process disappears for any reason -- including SIGKILL -- while a
matrix run has it stopped. The watchdog exits as soon as the container is running again.
"""
from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

import host_state

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw"
RESULTS = HERE / "results.jsonl"
LOG = HERE / "run.log"
PROMPTS = HERE / "prompts"
AVALANCHE = Path(os.environ.get("AVALANCHE_DIR", "/home/tonym/Projects/avalanche"))
STRATA_BIN = os.environ.get("STRATA_BIN", str(AVALANCHE / "build/gfx1201/strata"))
COMPOSE_DIR = Path(os.environ.get("STRATA_COMPOSE_DIR", "/home/tonym/Projects/strata-avalanche"))
DATA = Path(os.environ.get("STRATA_DATA_DIR", "/home/tonym/Projects/strata/docker/strata-qwen4/data"))
MODELS = Path(os.environ.get("STRATA_MODELS_DIR", "/mnt/storage/models"))
PROFILE = str(DATA / "run/qwen4-35b-learned-profile.bin")  # read only: no --expert-profile-save
HEAD = str(MODELS / "heads/qwen4-35b-a3b-head-q4_0.gguf")
VRAM_USED = sorted(Path("/sys/class/drm").glob("card*/device/mem_info_vram_used"))
QUIET_S = 15 * 60
MAX_WAIT_S = 10 * 3600
CPU_WAIT_S = 5 * 60  # per case; the live container is down meanwhile, so it is short. The case then runs anyway.

QUANTS = {
    "Q3": "UD-Q3_K_XL",
    "Q4": "UD-Q4_K_XL",
    "I2XS": "UD-IQ2_XS",
    "I2S": "UD-IQ2_S",
    "I2M": "UD-IQ2_M",
    # UD-IQ2_S with one block of 8 layers' experts taken from UD-Q3_K_XL (splice_gguf.py)
    **{f"X{a}": f"MIX-S-Q3L{a}" for a in (0, 8, 16, 24, 32)},
}
# Avalanche's saved champion presets (configs/avalanche-q{3,4}-champ.env), the starting point of every sweep
BASE = {
    "Q3": dict(reserve=512, spec=3, kv="k8v4", kv_res=32768, pcie="0", prefill="auto",
               env={"STRATA_PLE_AUTO_RAM": "1", "STRATA_PF_FEWROWS": "1"}),
    "Q4": dict(reserve=1024, spec=4, kv="k8v4", kv_res=32768, pcie="0", prefill="auto",
               env={"STRATA_PLE_AUTO_RAM": "0", "STRATA_PF_FEWROWS": "0"}),
}
for _q in QUANTS:
    BASE.setdefault(_q, BASE["Q3"])  # low-bit candidates start from Q3's preset (variant() deep-copies it)
COMMON_ENV = {"STRATA_ROUTE_TAIL_SKIP": "0", "STRATA_HIPBLASLT_TABLE": "on", "STRATA_ROUTE_WIN": "1"}

RE = {
    "slots": re.compile(r"expert cache (\d+) slots, ([\d.]+) GiB of VRAM"),
    "decode": re.compile(r"decode\s+(\d+) tokens in ([\d.]+) ms\s+->\s+([\d.]+) tok/s"),
    "prefill": re.compile(r"prefill\s+(\d+) tokens in ([\d.]+) ms\s+->\s+([\d.]+) tok/s"),
    "spec": re.compile(r"speculation\s+(\d+) rounds of (\d+), drafts accepted (\d+) of (\d+) \(([\d.]+)\), ([\d.]+) tokens per round"),
    "verify": re.compile(r"wait for rings ([\d.]+)\s+pool ([\d.]+)\s+host ([\d.]+)"),
    "mtp": re.compile(r"mtp\s+([\d.]+) ms/round drafting"),
}


def log(msg: str) -> None:
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    with LOG.open("a") as f:
        f.write(line + "\n")


def vram_used_gib() -> float:
    return max(int(p.read_text()) for p in VRAM_USED) / 2**30


def foreign_engines(mine: int | None = None) -> list[str]:
    out = []
    for p in Path("/proc").iterdir():
        if not p.name.isdigit() or (mine and int(p.name) == mine):
            continue
        try:
            argv = (p / "cmdline").read_bytes().split(b"\0")
        except OSError:
            continue
        if argv and argv[0] and os.path.basename(argv[0].decode(errors="replace")) in ("strata", "strata-vision"):
            out.append(f"{p.name} {argv[0].decode(errors='replace')}")
    return out


def avalanche_last_change() -> float:
    newest = 0.0
    for root, dirs, files in os.walk(AVALANCHE):
        dirs[:] = [d for d in dirs if d not in ("CMakeFiles", ".git", "__pycache__")]
        for name in files:
            try:
                newest = max(newest, os.stat(os.path.join(root, name)).st_mtime)
            except OSError:
                pass
    return newest


def gpu_free() -> bool:
    return not foreign_engines() and vram_used_gib() < 3.0


def wait_until_quiet(first: bool) -> None:
    t0 = time.time()
    quiet_since = None
    while True:
        busy = foreign_engines()
        idle = not busy and vram_used_gib() < 3.0
        recent = time.time() - avalanche_last_change() < QUIET_S if first else False
        if idle and not recent:
            quiet_since = quiet_since or time.time()
            if not first or time.time() - quiet_since >= 60:
                return
        else:
            quiet_since = None
        if time.time() - t0 > MAX_WAIT_S:
            log("gave up waiting for the GPU")
            raise SystemExit(3)
        if int(time.time() - t0) % 300 < 30:
            log(f"waiting: engines={busy[:2]} vram={vram_used_gib():.1f} GiB avalanche_recent={recent}")
        time.sleep(30)


def model_dir(name: str) -> Path:
    """The published quants are in MODELS; locally built mixes are on the NVMe drive, in DATA/mix."""
    return DATA / "mix" / name if (DATA / "mix" / name).exists() else MODELS / name


def build_cmd(q: str, ctx_k: int, cfg: dict) -> tuple[list[str], dict]:
    name = QUANTS[q]
    cmd = [
        cfg.get("bin", STRATA_BIN),
        "--pack", str(DATA / f"packs/Qwen4-35B-A3B-{name}"),
        "--native", str(model_dir(name) / f"Qwen4-35B-A3B-{name}-00001-of-00002.gguf"),
        "--expert-cache", "auto",
        "--prefill", cfg["prefill"],
        "--max-context", "262144",
        "--kv", cfg["kv"],
        "--kv-resident", str(cfg["kv_res"]),
        "--pcie-frac", cfg["pcie"],
        "--vram-reserve-mib", str(cfg["reserve"]),
        "--resident-budget-gib", "19",
        "--expert-profile", PROFILE,
        "--native-head-gguf", HEAD,
        "--tokens-file", str(PROMPTS / cfg.get("prompt", f"long_{ctx_k}k.tokens")),
        "--max-new", str(cfg.get("max_new", 512)),
        "--greedy",
        "--mtp", str(DATA / f"mtp/Qwen4-35B-A3B-{name}"),
        "--spec", str(cfg["spec"]),
        *cfg.get("extra", []),
    ]
    for f in cfg.get("drop", ()):   # flags to leave to the engine's own defaults
        k = cmd.index(f)
        del cmd[k:k + 2]
    if "profile" in cfg:
        cmd[cmd.index("--expert-profile") + 1] = cfg["profile"]
    env = {**os.environ, **({} if cfg.get("bare") else COMMON_ENV), **cfg["env"]}   # dict-literal merge: a case's env wins over COMMON_ENV (run_flags' nowin needs that)
    return cmd, env


def run_case(label: str, q: str, ctx_k: int, cfg: dict, idle_wait: bool = True) -> dict:
    if not gpu_free():
        log(f"GPU busy before {label}; waiting")
        wait_until_quiet(first=False)
    if idle_wait:
        host_state.wait_cpu_idle(CPU_WAIT_S, log)
    cmd, env = build_cmd(q, ctx_k, cfg)
    t0 = time.time()
    with subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as p:
        with host_state.Sampler(skip=p.pid) as sampler:
            try:
                so, se = p.communicate(timeout=1200)
                out, rc = so + "\n" + se, p.returncode
            except subprocess.TimeoutExpired:
                p.kill()
                so, se = p.communicate()
                out, rc = f"{so}\n{se}\nTIMEOUT", -9
            except BaseException:  # Ctrl-C / SIGTERM: never leave an engine behind
                p.kill()
                raise
    wall = round(time.time() - t0, 1)
    (RAW / f"{label}.txt").write_text(" ".join(cmd) + "\n" + json.dumps(cfg["env"]) + "\n\n" + out)
    row = {"label": label, "quant": q, "ctx_k": ctx_k, "rc": rc, "wall_s": wall,
           **{k: v for k, v in cfg.items() if k != "env"}, "env": cfg["env"]}
    if m := RE["slots"].search(out):
        row["slots"], row["cache_gib"] = int(m[1]), float(m[2])
    if m := RE["prefill"].search(out):
        row["prefill_tokens"], row["prefill_ms"], row["prefill_tps"] = int(m[1]), float(m[2]), float(m[3])
    if m := RE["decode"].search(out):
        row["decode_tokens"], row["decode_ms"], row["decode_tps"] = int(m[1]), float(m[2]), float(m[3])
    if m := RE["spec"].search(out):
        row["accept"], row["tok_per_round"] = float(m[5]), float(m[6])
    if m := RE["verify"].search(out):
        row["rings_ms"], row["pool_ms"], row["host_ms"] = float(m[1]), float(m[2]), float(m[3])
    if m := RE["mtp"].search(out):
        row["mtp_ms"] = float(m[1])
    row["pool_gbs"] = host_state.pool_gbs(out)
    row["cpu_slowed"] = host_state.cpu_slowed(q, row["pool_gbs"])
    row["host"] = sampler.summary()
    if rc != 0:
        row["error_tail"] = "\n".join(out.splitlines()[-12:])
    with RESULTS.open("a") as f:
        f.write(json.dumps(row) + "\n")
    log(f"{'OK ' if rc == 0 else 'FAIL'} {label:34s} slots={row.get('slots', '-')} "
        f"prefill={row.get('prefill_tps', 0):7.0f} decode={row.get('decode_tps', 0):6.1f} "
        f"acc={row.get('accept', 0):.2f} wall={wall}s rc={rc}"
        + (f"  CPU-SLOWED pool={row['pool_gbs']} GB/s other={row['host'].get('top_other')}" if row["cpu_slowed"] else ""))
    return row


def variant(q: str, **kw) -> dict:
    cfg = json.loads(json.dumps(BASE[q]))
    env = kw.pop("env", None)
    cfg.update(kw)
    if env:
        cfg["env"].update(env)
    return cfg


def stage_ab() -> list[tuple[str, str, int, dict]]:
    cases = []
    # A: both presets across context lengths
    for q in ("Q3", "Q4"):
        for k in (32, 64, 128):
            cases.append((f"A_{q}_base_{k}k", q, k, variant(q)))
    # B: one factor at a time from each preset, at 64k and 128k
    for q in ("Q3", "Q4"):
        b = BASE[q]
        sweeps = [
            ("kv_int8", dict(kv="int8")),
            ("kv_q4_0", dict(kv="q4_0")),
            ("kvres_20480", dict(kv_res=20480)),
            ("kvres_65536", dict(kv_res=65536)),
            ("spec_2", dict(spec=2)),
            (f"spec_{7 - b['spec']}", dict(spec=7 - b["spec"])),  # Q3: 4, Q4: 3
            ("pcie_0.25", dict(pcie="0.25")),
            ("chunk_16k", dict(env={"STRATA_GFX12_CHUNK": "16"})),
            ("fewrows_flip", dict(env={"STRATA_PF_FEWROWS": "0" if b["env"]["STRATA_PF_FEWROWS"] == "1" else "1"})),
            ("plram_flip", dict(env={"STRATA_PLE_AUTO_RAM": "0" if b["env"]["STRATA_PLE_AUTO_RAM"] == "1" else "1"})),
        ]
        sweeps += [(f"reserve_{r}", dict(reserve=r)) for r in (512, 1024, 2048) if r != b["reserve"]]
        for name, kw in sweeps:
            for k in (64, 128):
                cases.append((f"B_{q}_{name}_{k}k", q, k, variant(q, **kw)))
        # repeat the base at the end to measure drift and run-to-run noise
        for k in (64, 128):
            cases.append((f"B_{q}_base_repeat_{k}k", q, k, variant(q)))
    return cases


# ---- killing the script safely: signals + a detached watchdog ----

def _term_handler(signum, frame) -> None:
    raise KeyboardInterrupt  # so main()'s finally block restarts the container, like Ctrl-C does


def _script_alive(pid: int) -> bool:
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return b"run_matrix" in f.read()
    except OSError:
        return False


def _container_running(compose_dir: Path) -> bool:
    try:
        cid = subprocess.run(["docker", "compose", "ps", "-q", "strata"], cwd=compose_dir,
                             capture_output=True, text=True).stdout.strip()
        if not cid:
            return False
        st = subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", cid],
                            capture_output=True, text=True).stdout.strip()
        return st == "true"
    except OSError:
        return False  # docker missing or the folder is gone: treat as "not running", try to start anyway


def start_watchdog() -> None:
    """Fork a detached watchdog that restarts the container if this process disappears (even via SIGKILL)
    while a matrix run has it stopped. No-op inside the watchdog itself."""
    if os.environ.get("STRATA_MATRIX_WATCHDOG"):
        return
    subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), "--watchdog", str(os.getpid()), str(COMPOSE_DIR)],
        env=dict(os.environ, STRATA_MATRIX_WATCHDOG="1"),
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def watchdog(parent_pid: int, compose_dir: Path) -> None:
    while _script_alive(parent_pid):
        time.sleep(30)
    if _container_running(compose_dir):
        log(f"watchdog: matrix script (pid {parent_pid}) is gone; container already running")
    else:
        log(f"watchdog: matrix script (pid {parent_pid}) died and the container was stopped; restarting it")
        subprocess.run(["docker", "compose", "start", "strata"], cwd=compose_dir, check=False)


def main() -> None:
    signal.signal(signal.SIGTERM, _term_handler)
    RAW.mkdir(exist_ok=True)
    stage = sys.argv[1] if len(sys.argv) > 1 else "AB"
    if stage == "AB":
        cases = stage_ab()
    else:
        cases = [(c["label"], c["quant"], c["ctx_k"], variant(c["quant"], **c.get("cfg", {})))
                 for c in json.loads(Path(stage).read_text())]
    done = set()
    if RESULTS.exists():
        done = {json.loads(l)["label"] for l in RESULTS.read_text().splitlines() if l.strip()}
    cases = [c for c in cases if c[0] not in done]
    log(f"stage {stage}: {len(cases)} cases to run ({len(done)} already done); waiting for a quiet GPU")
    wait_until_quiet(first=True)
    log("GPU quiet; stopping the live strata container")
    start_watchdog()  # before the stop: a kill from here on is still recoverable
    subprocess.run(["docker", "compose", "stop", "strata"], cwd=COMPOSE_DIR, check=False)
    try:
        for c in cases:
            run_case(*c)
    finally:
        log("starting the live strata container again")
        subprocess.run(["docker", "compose", "start", "strata"], cwd=COMPOSE_DIR, check=False)
    log("done")


if __name__ == "__main__":
    if len(sys.argv) > 3 and sys.argv[1] == "--watchdog":
        watchdog(int(sys.argv[2]), Path(sys.argv[3]))
    else:
        main()
