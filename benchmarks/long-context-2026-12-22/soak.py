#!/usr/bin/env python3
"""soak.py MINUTES: mixed work on the live container, with checked answers. -> soak_launch.log

Random mix (fixed seed): short chats, a repeated greedy reply whose text must not change, two at once, long documents of random
length with hidden facts (some continued with a second question), thinking and tool calls. Every line has the free GPU memory;
anything failed or different is printed with BAD.
"""
import glob
import json
import random
import sys
import threading
import time
import urllib.request

import live_eval as L
import recall_eval as R

rnd = random.Random(42)
TOOL = [{"type": "function", "function": {"name": "read_file", "description": "Read a file", "parameters": {
    "type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}}]
bad = n = 0
low = 1 << 40
ref: dict[str, str] = {}


def free_mib() -> int:
    best = 0
    for d in glob.glob("/sys/class/drm/card*/device/mem_info_vram_total"):
        t = int(open(d).read())
        if t > 12 << 30:
            best = (t - int(open(d.replace("_total", "_used")).read())) >> 20
    return best


def call(msgs: list, n_tok: int, think: bool = False, **kw) -> dict:
    b = {"model": "eval", "temperature": 0, "max_tokens": n_tok, "messages": msgs, "chat_template_kwargs": {"enable_thinking": think}, **kw}
    r = urllib.request.Request("http://127.0.0.1:8090/v1/chat/completions", json.dumps(b).encode(),
                               {"Content-Type": "application/json", "Authorization": f"Bearer {L.KEY}"})
    return json.load(urllib.request.urlopen(r, timeout=300))["choices"][0]["message"]


def user(t: str) -> list:
    return [{"role": "user", "content": t}]


def same(p: str) -> str:
    t = call(user(p), 500)["content"]
    return "" if ref.setdefault(p, t) == t else "text changed"


def doc() -> str:
    k = rnd.randrange(3)
    text, facts = R.document(k)
    cut = rnd.randrange(8000, len(text))
    text = f"Session {rnd.random()}\n" + text[:cut]
    want = {a: b for a, b in facts.items() if b in text}
    if not want:
        return ""
    m = user(text + "\n\nComments in the code above give access codes for stations. List the code for each of these stations, one `name: code` per line: " + ", ".join(want))
    a = call(m, 900)["content"]
    miss = [x for x in want if want[x] not in a]
    if rnd.random() < 0.5:
        one = rnd.choice(list(want))
        b = call([*m, {"role": "assistant", "content": a}, *user(f"What is the code of {one} again? Only the code.")], 60)["content"]
        miss += [one + " (follow-up)"] if want[one] not in b else []
    return f"missed {len(miss)} of {len(want)}" if miss else ""


def pair() -> str:
    out: list = []

    def one(p: str) -> None:
        try:
            out.append(same(p))
        except Exception as e:  # noqa: BLE001 - every failure is a finding here
            out.append(repr(e))
    ts = [threading.Thread(target=one, args=(p,)) for p in L.PROMPTS[:2]]
    [t.start() for t in ts]
    [t.join() for t in ts]
    return "; ".join(x for x in out if x)


JOBS = {"same": lambda: same(rnd.choice(L.PROMPTS)), "doc": doc, "pair": pair,
        "think": lambda: "" if "prime" in (call(user("Is 1009 prime? Answer briefly."), 2000, True)["content"] or "").lower() else "wrong",
        "tool": lambda: "" if call(user("Show me what is in /etc/hostname"), 800, True, tools=TOOL).get("tool_calls") else "no tool call"}

end = time.time() + 60 * float(sys.argv[1])
while time.time() < end:
    k = rnd.choices(list(JOBS), [4, 5, 2, 1, 1])[0]
    t0 = time.time()
    try:
        r = JOBS[k]()
    except Exception as e:  # noqa: BLE001
        r = repr(e)
    n += 1
    bad += bool(r)
    f = free_mib()
    low = min(low, f)
    print(time.strftime("%H:%M:%S"), f"{k:5} {time.time() - t0:5.1f} s free {f} MiB", f"BAD {r}" if r else "", flush=True)
print(f"SOAK {n} jobs, {bad} bad, least free {low} MiB")
