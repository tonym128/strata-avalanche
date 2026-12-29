#!/usr/bin/env python3
"""GPU busy and idle time during decode, from a rocprofv3 kernel trace.

Usage: trace_gaps.py KERNEL_TRACE.csv ROUNDS DECODE_MS     (both from the engine's own report of the traced run)
The last DECODE_MS of the trace is decode. Overlapping kernels count once.
"""
import collections
import csv
import sys


def main(path: str, rounds: int, decode_ms: float) -> None:
    K = []
    with open(path) as f:
        for r in csv.DictReader(f):
            K.append((int(r["Start_Timestamp"]), int(r["End_Timestamp"]), r["Kernel_Name"].replace("(anonymous namespace)::", "").removeprefix("void ").replace("strata::kernels::", "").split("(")[0]))
    K.sort()
    last = max(k[1] for k in K)
    D = [k for k in K if k[0] >= last - decode_ms * 1e6]
    span = last - D[0][0]
    end, idle, gaps = D[0][1], 0, []
    busy = collections.Counter()
    pair = collections.Counter()
    prev = D[0]
    for k in D:
        busy[k[2]] += k[1] - k[0]
        if k[0] > end:
            g = k[0] - end
            idle += g
            gaps.append(g)
            pair[(prev[2], k[2])] += g
        if k[1] >= end:
            end, prev = k[1], k
    print(f"{len(D)} launches, {len(D) / rounds:.0f} per round")
    print(f"decode {span / 1e6:.0f} ms, {span / 1e6 / rounds:.2f} ms/round; idle {idle / span:.1%} = {idle / 1e6 / rounds:.2f} ms/round")
    for lo, hi in ((0, 2e3), (2e3, 5e3), (5e3, 2e4), (2e4, 1e5), (1e5, 1e12)):
        x = [g for g in gaps if lo <= g < hi]
        print(f"  gaps {lo / 1e3:>5.0f}-{hi / 1e3:<10.0f} us: {len(x) / rounds:7.1f} per round, {sum(x) / 1e6 / rounds:.2f} ms/round")
    print("longest total idle between (previous, next):")
    for (a, b), g in pair.most_common(8):
        print(f"  {g / 1e6 / rounds:.3f} ms/round  {a[:55]} -> {b[:55]}")
    print("busiest kernels:")
    c = collections.Counter(k[2] for k in D)
    for n, t in busy.most_common(14):
        print(f"  {t / 1e6 / rounds:.3f} ms/round  {c[n] / rounds:6.1f} calls/round  {n[:90]}")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), float(sys.argv[3])) if len(sys.argv) == 4 else sys.exit(__doc__)
