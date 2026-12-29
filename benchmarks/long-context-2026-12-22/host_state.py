"""Host CPU state around a benchmark run: is something else using the cores the engine needs?

The engine computes its non-resident experts on all 6 physical cores, so another CPU-heavy process (or a
throttled clock) slows decode without touching the GPU. Used by run_matrix.run_case and run_clean.py.
"""
from __future__ import annotations

import os
import re
import threading
import time
from pathlib import Path

TICK = os.sysconf("SC_CLK_TCK")
CPUFREQ = Path("/sys/devices/system/cpu/cpu0/cpufreq")
BUSY_CORES = float(os.environ.get("STRATA_BUSY_CORES", "0.75"))  # other processes' CPU use that counts as busy

# Expert-pool throughput ("X GB/s over the rows phases") below which a run's CPU side was slowed.
# Q3 rows split cleanly: 0.3-7.0 slow, 15.0-20.2 clean. Q4 is provisional: two clean rows (25.7, 26.4).
POOL_GBS_MIN = {"Q3": 12.0, "Q4": 18.0}
RE_POOL_GBS = re.compile(r"([\d.]+) GB/s over the rows phases")


def pool_gbs(out: str) -> float | None:
    m = RE_POOL_GBS.search(out)
    return float(m[1]) if m else None


def cpu_slowed(quant: str, gbs: float | None) -> bool | None:
    """True if the engine's CPU expert pool ran below its clean throughput; None if unknown."""
    return None if gbs is None or quant not in POOL_GBS_MIN else gbs < POOL_GBS_MIN[quant]


def _proc_ticks() -> dict[int, tuple[str, int]]:
    out = {}
    for p in Path("/proc").iterdir():
        if not p.name.isdigit():
            continue
        try:
            s = (p / "stat").read_text()
        except OSError:
            continue
        name = s[s.index("(") + 1:s.rindex(")")]
        f = s[s.rindex(")") + 2:].split()
        out[int(p.name)] = (name, int(f[11]) + int(f[12]))
    return out


def _mhz() -> float:
    v = []
    for p in Path("/sys/devices/system/cpu").glob("cpu[0-9]*/cpufreq/scaling_cur_freq"):
        try:
            v.append(int(p.read_text()) / 1000)
        except OSError:
            pass
    return sum(v) / len(v) if v else 0.0


def power_state() -> dict:
    def rd(n: str) -> str:
        try:
            return (CPUFREQ / n).read_text().strip()
        except OSError:
            return "?"
    return {"governor": rd("scaling_governor"), "epp": rd("energy_performance_preference")}


class Sampler:
    """Every `every` seconds: CPU cores used by every process except `skip`, and the mean core clock."""

    def __init__(self, skip: int | None = None, every: float = 2.0):
        self.skip, self.every = skip, every
        self.rows: list[tuple[float, float, dict[str, float]]] = []  # (other cores, MHz, cores by process name)
        self._stop = threading.Event()
        self._t = threading.Thread(target=self._run, daemon=True)

    def _run(self) -> None:
        prev, t_prev = _proc_ticks(), time.monotonic()
        while not self._stop.wait(self.every):
            cur, t = _proc_ticks(), time.monotonic()
            by: dict[str, float] = {}
            for pid, (name, ticks) in cur.items():
                if pid in (self.skip, os.getpid()):
                    continue
                d = ticks - prev[pid][1] if pid in prev else ticks
                if d > 0:
                    by[name] = by.get(name, 0.0) + d / TICK / (t - t_prev)
            self.rows.append((sum(by.values()), _mhz(), by))
            prev, t_prev = cur, t

    def __enter__(self) -> "Sampler":
        self._t.start()
        return self

    def __exit__(self, *exc) -> None:
        self._stop.set()
        self._t.join(timeout=10)

    def summary(self, tail_s: float = 12.0) -> dict:
        """Means over the run and over its last seconds (where decode happens), plus the busiest other processes."""
        if not self.rows:
            return {}
        tail = self.rows[-max(1, round(tail_s / self.every)):]
        by: dict[str, float] = {}
        for _, _, b in self.rows:
            for k, v in b.items():
                by[k] = by.get(k, 0.0) + v / len(self.rows)
        top = sorted(by.items(), key=lambda kv: -kv[1])[:3]

        def mean(rows, i):
            return sum(r[i] for r in rows) / len(rows)

        return {"other_cores": round(mean(self.rows, 0), 2), "other_cores_tail": round(mean(tail, 0), 2),
                "other_cores_max": round(max(r[0] for r in self.rows), 2),
                "cpu_mhz": round(mean(self.rows, 1)), "cpu_mhz_tail": round(mean(tail, 1)),
                "top_other": {k: round(v, 2) for k, v in top}, **power_state()}


def measure(seconds: float = 10.0) -> dict:
    with Sampler(every=1.0) as s:
        time.sleep(seconds + 0.5)
    return s.summary()


def wait_cpu_idle(max_wait_s: float, log=print) -> bool:
    """Wait until other processes use fewer than BUSY_CORES cores over 10 s. False if it never happened."""
    t0 = time.time()
    while True:
        st = measure()
        if st.get("other_cores", 0.0) < BUSY_CORES:
            return True
        if time.time() - t0 >= max_wait_s:
            log(f"CPU still busy after {max_wait_s / 60:.0f} min: {st['other_cores']} cores, {st['top_other']}")
            return False
        log(f"waiting for an idle CPU: {st['other_cores']} cores used by {st['top_other']}")
        time.sleep(20)


if __name__ == "__main__":
    st = measure()
    print(st)
    print("CPU is", "IDLE" if st["other_cores"] < BUSY_CORES else "BUSY", f"(limit {BUSY_CORES} cores)")
