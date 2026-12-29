"""Runs inside the judge container: contest_judge.py SOURCES_DIR ZIPS_DIR WORKERS -> one JSON line per submission.

SOURCES_DIR holds PROBLEM_ID.cpp or PROBLEM_ID@NAME.cpp. Each is compiled, run on every official test under the contest's
own time (CPU seconds) and memory limits, and checked by the contest's own checker. The first failed test ends it.
"""
import json, os, re, resource, subprocess, sys, tempfile, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def limits(cpu_s, mem_b):
    def f():
        resource.setrlimit(resource.RLIMIT_CPU, (int(cpu_s) + 1, int(cpu_s) + 2))
        resource.setrlimit(resource.RLIMIT_AS, (mem_b, mem_b))
        resource.setrlimit(resource.RLIMIT_FSIZE, (256 << 20, 256 << 20))
        resource.setrlimit(resource.RLIMIT_STACK, (resource.RLIM_INFINITY, resource.RLIM_INFINITY))
    return f


def judge(src: Path, zips: Path) -> dict:
    pid = src.stem.split("@")[0]
    out = {"id": src.stem, "ok": False, "verdict": "", "passed": 0, "tests": 0, "max_cpu_s": 0.0}
    with tempfile.TemporaryDirectory(dir="/tmp") as t, zipfile.ZipFile(zips / f"{pid}.zip") as z:
        t = Path(t)
        cfg = z.read("config.yaml").decode()
        limit = float(re.search(r"time_limit:\s*([\d.]+)s", cfg)[1])
        mem = int(re.search(r"memory_limit:\s*(\d+)m", cfg)[1]) << 20
        n = out["tests"] = sum(map(int, re.findall(r"n_cases:\s*(\d+)", cfg)))
        for name in z.namelist():
            if "/" not in name and name.endswith((".cpp", ".h")):
                (t / name).write_bytes(z.read(name))
        c = subprocess.run(["g++", "-O2", "-std=c++17", "-o", t / "checker", t / "checker.cpp"], capture_output=True, text=True, cwd=t)
        if c.returncode:
            return {**out, "verdict": "JUDGE ERROR: checker does not compile: " + c.stderr[-300:]}
        c = subprocess.run(["g++", "-O2", "-std=c++20", "-o", t / "sol", src], capture_output=True, text=True, timeout=120)
        if c.returncode:
            return {**out, "verdict": "compile error", "detail": c.stderr[:400]}
        for i in range(1, n + 1):
            (t / "in").write_bytes(z.read(f"testdata/{i}.in"))
            with open(t / "in", "rb") as fi, open(t / "out", "wb") as fo:
                p = subprocess.Popen([t / "sol"], stdin=fi, stdout=fo, stderr=subprocess.DEVNULL, preexec_fn=limits(limit, mem), cwd=t)
                try:
                    timer = __import__("threading").Timer(3 * limit + 5, p.kill)
                    timer.start()
                    _, status, ru = os.wait4(p.pid, 0)
                finally:
                    timer.cancel()
                p.returncode = os.waitstatus_to_exitcode(status)
            cpu = ru.ru_utime + ru.ru_stime
            out["max_cpu_s"] = max(out["max_cpu_s"], round(cpu, 2))
            if cpu > limit or p.returncode in (-9, -24):
                return {**out, "verdict": f"time limit on test {i}"}
            if p.returncode:
                return {**out, "verdict": f"runtime error {p.returncode} on test {i}"}
            (t / "ans").write_bytes(z.read(f"testdata/{i}.ans"))
            if subprocess.run([t / "checker", t / "in", t / "out", t / "ans"], capture_output=True, timeout=60, cwd=t).returncode:
                return {**out, "verdict": f"wrong answer on test {i}"}
            out["passed"] = i
    return {**out, "ok": True, "verdict": "accepted"}


def safe(src, zips):
    try:
        return judge(src, zips)
    except Exception as e:
        return {"id": src.stem, "ok": False, "verdict": f"JUDGE ERROR: {e!r}"}


if __name__ == "__main__":
    srcs = sorted(Path(sys.argv[1]).glob("*.cpp"))
    with ThreadPoolExecutor(int(sys.argv[3])) as ex:
        for r in ex.map(lambda s: safe(s, Path(sys.argv[2])), srcs):
            print(json.dumps(r), flush=True)
