#!/usr/bin/env python3
"""Where live requests spend their time, from the production engine log. Usage: show_live.py ENGINE_LOG"""
import re, statistics as st, sys
R = re.compile(r"serve: prompt (\d+) tokens = (\d+) reused \+ (\d+) read in ([\d.]+) ms .*?, (\d+) generated in ([\d.]+) ms \(([\d.]+) tok/s\)(?:, drafts accepted (\d+) of (\d+))?")
S = re.compile(r"serve: suffix drafts: (\d+) windows, (\d+) of (\d+) drafts accepted")
rows = []; build = ""; per = []
for line in open(sys.argv[1], errors="replace"):
    if "engine started:" in line:
        build = line[:200]
        m = re.search(r"started: (.*)", line); per.append([line.split("]")[1][:20].strip(), 0, re.search(r"packs/(\S+)", line)[1] if "packs/" in line else "?"])
    if m := R.search(line):
        rows.append(dict(n=int(m[1]), reused=int(m[2]), read=int(m[3]), pre=float(m[4]), gen=int(m[5]), dec=float(m[6]),
                         tps=float(m[7]), acc=int(m[8] or 0), prop=int(m[9] or 0), sfx=0, win=0, start=len(per), pack=per[-1][2] if per else "?"))
    elif rows and (m := S.search(line)):
        rows[-1]["sfx"], rows[-1]["win"] = int(m[2]), int(m[1])
def q(v, p): v = sorted(v); return v[min(len(v) - 1, int(p * len(v)))]
def show(name, r):
    if not r: return
    pre, dec, gen = (sum(x[k] for x in r) for k in ("pre", "dec", "gen"))
    long = [x["tps"] for x in r if x["gen"] >= 200]
    print(f"{name}: {len(r)} requests, {gen} tokens generated")
    print(f"  wall time: prompt {pre/6e4:.0f} min ({100*pre/(pre+dec):.0f}%), decode {dec/6e4:.0f} min; aggregate decode {1000*gen/dec:.1f} tok/s")
    print(f"  prompt tokens reused {100*sum(x['reused'] for x in r)/max(1,sum(x['n'] for x in r)):.1f}%; prompt size median {q([x['n'] for x in r],.5)}, p90 {q([x['n'] for x in r],.9)}")
    print(f"  time to first token: median {q([x['pre'] for x in r],.5)/1e3:.1f} s, p90 {q([x['pre'] for x in r],.9)/1e3:.1f} s, max {max(x['pre'] for x in r)/1e3:.0f} s")
    big = [x for x in r if x["read"] > 8000]
    print(f"  requests that read >8k tokens: {len(big)}, {100*sum(x['pre'] for x in big)/pre:.0f}% of prompt time")
    if long: print(f"  decode of replies >=200 tokens (n={len(long)}): p10 {q(long,.1):.0f}, median {q(long,.5):.0f}, p90 {q(long,.9):.0f} tok/s")
    print(f"  accepted drafts from context lookup: {100*sum(x['sfx'] for x in r)/max(1,sum(x['acc'] for x in r)):.0f}%; that is {100*sum(x['sfx'] for x in r)/gen:.0f}% of all output tokens")
show("ALL", rows)
packs = sorted({x["pack"] for x in rows})
for p in packs: show(p, [x for x in rows if x["pack"] == p])
last = max(x["start"] for x in rows); show("latest engine start", [x for x in rows if x["start"] == last])
L = [x for x in rows if x["gen"] >= 200]
print("\nreplies >=200 tokens by lookup share:")
for lo, hi in ((0, .1), (.1, .25), (.25, .5), (.5, 1.01)):
    b = [x for x in L if lo <= x["sfx"] / x["gen"] < hi]
    if b: print(f"  {int(lo*100):3d}-{min(100,int(hi*100)):3d}% of output: {len(b):4d} replies, {100*sum(x['gen'] for x in b)/sum(x['gen'] for x in L):4.0f}% of tokens, median {st.median(x['tps'] for x in b):.0f} tok/s")
