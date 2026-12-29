#!/usr/bin/env python3
"""trace_width.py T1_DIR T4_DIR T8_DIR: us per round for each kernel at window widths 1, 4 and 8 (decode part, median round)."""
import collections, csv, pathlib, re, sys
def load(d):
    f = next(pathlib.Path(d).rglob("*kernel_trace.csv")); lab = pathlib.Path(d).name
    t = (pathlib.Path(__file__).parent / "raw" / f"{lab}.txt").read_text(errors="replace")
    ms = float(re.search(r"^decode\s+\d+ tokens in ([\d.]+) ms", t, re.M).group(1)); n = int(re.search(r"^speculation\s+(\d+) rounds", t, re.M).group(1))
    K = []
    for r in csv.DictReader(f.open()):
        k = r["Kernel_Name"].replace("(anonymous namespace)::", "").removeprefix("void ").replace("strata::kernels::", "").split("(")[0]
        K.append((int(r["Start_Timestamp"]), int(r["End_Timestamp"]), k[:80]))
    end = max(k[1] for k in K); D = [k for k in K if k[0] >= end - ms * 1e6 * .9]
    a = collections.defaultdict(lambda: [0, 0.0])
    for s, e, k in D: a[k][0] += 1; a[k][1] += (e - s) / 1e3
    n *= .9
    return {k: (c / n, u / n) for k, (c, u) in a.items()}, ms / n * .9
A = [load(d) for d in sys.argv[1:4]]
print("ms/round", [round(a[1], 2) for a in A], " kernel ms/round", [round(sum(v[1] for v in a[0].values()) / 1e3, 2) for a in A], " launches", [round(sum(v[0] for v in a[0].values())) for a in A])
base = lambda k: re.sub(r"[<,].*", "", k)
for full in (False, True):
    B = []
    for a, _ in A:
        b = collections.defaultdict(lambda: [0, 0.0])
        for k, (c, u) in a.items():
            q = k if full else base(k); b[q][0] += c; b[q][1] += u
        B.append(b)
    print("--- us/round at 1, 4, 8 | launches |", "full name" if full else "family")
    for k in sorted(set().union(*B), key=lambda k: -max(b[k][1] for b in B))[:34]:
        print(" ".join(f"{b[k][1]:7.0f}" for b in B), "|", " ".join(f"{b[k][0]:5.0f}" for b in B), "|", k)
