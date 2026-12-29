#!/usr/bin/env python3
"""trace_chain.py RUN_DIR ROUNDS DECODE_MS: launches per kernel, and one layer's launches in order with their gaps."""
import collections
import csv
import pathlib
import sys

f = next(pathlib.Path(sys.argv[1]).rglob("*kernel_trace.csv"))
N, ms = int(sys.argv[2]), float(sys.argv[3])
K = []
for r in csv.DictReader(f.open()):
    n = r["Kernel_Name"].replace("(anonymous namespace)::", "").removeprefix("void ").replace("strata::kernels::", "").split("(")[0][:62]
    K.append((int(r["Start_Timestamp"]), int(r["End_Timestamp"]), n, int(r["Grid_Size_X"]) // max(1, int(r["Workgroup_Size_X"]))))
K.sort()
last = max(k[1] for k in K)
D = [k for k in K if k[0] >= last - ms * 1e6]
c, t = collections.Counter(k[2] for k in D), collections.Counter()
for k in D:
    t[k[2]] += k[1] - k[0]
for n, x in c.most_common(36):
    print(f"{x / N:6.1f} {t[n] / x / 1e3:6.2f} us {n}")
m = [j for j, k in enumerate(D) if k[2].startswith("native_gu_fused")]
m = m[len(m) // 2]
print("--- in order: length, gap before, workgroups")
for a, b in zip(D[m - 2:m + 90], D[m - 1:m + 91]):
    print(f"{(b[1] - b[0]) / 1e3:6.1f} {(b[0] - a[1]) / 1e3:5.1f} {b[3]:5d} {b[2]}")
