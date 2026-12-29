#!/usr/bin/env python3
"""repeat_eval.py [N]: the live engine answers each live_eval prompt N times, greedy; how many different texts, where they part, and what follows."""
import collections, json, sys, urllib.request
import live_eval as L
n = int(sys.argv[1]) if len(sys.argv) > 1 else 10
for i, p in enumerate(L.PROMPTS):
    c = collections.Counter()
    for _ in range(n):
        b = {"model": "eval", "temperature": 0, "max_tokens": 400, "messages": [{"role": "user", "content": p}], "chat_template_kwargs": {"enable_thinking": False}}
        r = urllib.request.Request("http://127.0.0.1:8090/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json", "Authorization": f"Bearer {L.KEY}"})
        c[json.load(urllib.request.urlopen(r, timeout=120))["choices"][0]["message"]["content"]] += 1
    t = [x for x, _ in c.most_common()]
    print(i, list(c.values()), flush=True)
    for u in t[1:3]:
        k = next((k for k, (x, y) in enumerate(zip(t[0], u)) if x != y), min(len(t[0]), len(u)))
        print("    at", k, "|", repr(t[0][max(0, k - 40):k + 60]), "\n         |", repr(u[max(0, k - 40):k + 60]))
