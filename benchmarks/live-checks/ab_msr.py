#!/usr/bin/env python3
"""Benchmark live server on 127.0.0.1:8090, reporting tok/s, tok/round, acc, and TRUE ms/round."""
import hashlib, json, re, sys, time
src = open('/home/tonym/Projects/strata/benchmarks/live-checks/smoke.py').read()
exec(src.split("d,s=ask(messages=[{'role':'user','content':'What is", 1)[0])
P = [
    'Write a Python class for an LRU cache with tests.',
    'Explain how TCP congestion control works, in about 500 words.',
    'Write a bash script that backs up a folder with rotation, and explain it.',
    'Refactor this into async code and explain: def f(urls):\n    return [requests.get(u).text for u in urls]',
]
L = '/home/tonym/Projects/strata/docker/strata-qwen4/data/run/engine.log'
ask(messages=[{'role': 'user', 'content': 'hi'}], max_tokens=20, **off)
n = sum(1 for _ in open(L, errors='replace'))
h = hashlib.sha256()
for _ in range(2):
    for p in P:
        d, _ = ask(messages=[{'role': 'user', 'content': p}], max_tokens=900, **off)
        h.update(d['choices'][0]['message']['content'].encode())
time.sleep(0.8)
t = ''.join(open(L, errors='replace').readlines()[n:])
g = [tuple(map(int, x)) for x in re.findall(r'tok/s\), (\d+) generated in (\d+) ms .*?drafts accepted (\d+) of (\d+)', t)]
toks = sum(x[0] for x in g)
ms = sum(x[1] for x in g)
acc = sum(x[2] for x in g)
att = sum(x[3] for x in g)
rds = max(1, toks - acc)
print(f"{sys.argv[1]:22s} tok={toks:5d} ms={ms:5d} tok/s={toks/ms*1e3:5.1f} acc={acc/max(1,att):.3f} tok/r={toks/rds:.2f} ms/r={ms/rds:.3f} text={h.hexdigest()[:12]}", flush=True)
