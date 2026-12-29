#!/usr/bin/env python3
"""Capture a fresh rocprofv3 kernel trace of live v0.2.42f (v42dpsa2) using run_matrix.build_cmd."""
import os, shutil, subprocess, sys, time
sys.path.insert(0, "/home/tonym/Projects/strata/benchmarks/long-context-2026-12-22")
import code_eval as ce

OUT = "/home/tonym/Projects/strata/benchmarks/long-context-2026-12-22/trace/V42F_PROFILE"
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT, exist_ok=True)

c = ce.rm.variant("I2M", **ce.SETTINGS["v42dpsa2"])
c["max_new"] = 512
cmd, _ = ce.rm.build_cmd("I2M", 32, c)
env = {**os.environ, **ce.rm.COMMON_ENV, **c["env"]}

full = ["rocprofv3", "--kernel-trace", "-f", "csv", "-d", OUT, "-o", "v42f", "--", *cmd]
print("CMD:", " ".join(cmd[:10]), "...", flush=True)

subprocess.run(["powerprofilesctl", "set", "performance"], check=False)
subprocess.run(["docker", "stop", "strata-avalanche-strata-1"], check=True, stdout=subprocess.DEVNULL)
try:
    time.sleep(3)
    with open(f"{OUT}/run.log", "w") as lf:
        r = subprocess.run(full, env=env, stdout=lf, stderr=subprocess.STDOUT, timeout=300)
    print(f"rc={r.returncode}", flush=True)
finally:
    subprocess.run(["docker", "start", "strata-avalanche-strata-1"], check=False, stdout=subprocess.DEVNULL)
    subprocess.run(["powerprofilesctl", "set", "power-saver"], check=False)
