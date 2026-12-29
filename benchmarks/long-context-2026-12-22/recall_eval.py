#!/usr/bin/env python3
"""Long-context recall: 20 facts hidden in ~100k tokens of source code, all asked for at once.

Usage: recall_eval.py run QUANT | report      (through `run_clean.py recall`)
Three documents with different code, facts and positions; greedy, thinking off.
"""
import glob
import json
import random
import sys
import time
import urllib.request

import code_eval as ce
import run_matrix as rm

OUT = rm.HERE / "recall_eval"
SRC = "/home/tonym/Projects/avalanche/src/engine/src"


def document(k: int) -> tuple[str, dict[str, str]]:
    rng = random.Random(100 + k)
    files = sorted(glob.glob(f"{SRC}/core/*.cpp") + glob.glob(f"{SRC}/program/*.cpp"))
    text = "".join(open(f, errors="replace").read() for f in rng.sample(files, len(files)))[:330_000]
    lines = text.split("\n")
    names = rng.sample(["amber", "basalt", "cobalt", "dune", "ember", "fjord", "garnet", "harbor", "indigo", "juniper", "krill",
                        "lagoon", "maple", "nectar", "onyx", "pebble", "quartz", "raven", "sable", "tundra"], 20)
    facts = {n: f"{rng.randrange(16**8):08x}" for n in names}
    for i, (n, v) in enumerate(facts.items()):
        lines.insert(int(len(lines) * (i + rng.random()) / 20), f"// station {n} uses access code {v}")
    return "\n".join(lines), facts


def run(q: str) -> None:
    OUT.mkdir(exist_ok=True)
    ce.OUT.mkdir(exist_ok=True)
    srv, key = ce.start(q)
    rows = []
    try:
        ce.wait_ready(srv, q)
        for k in range(3):
            doc, facts = document(k)
            body = {"model": "eval", "temperature": 0, "max_tokens": 1500, "chat_template_kwargs": {"enable_thinking": False},
                    "messages": [{"role": "user", "content": doc + "\n\nComments in the code above give access codes for stations. "
                                  "List the code for each of these stations, one `name: code` per line: " + ", ".join(sorted(facts))}]}
            req = urllib.request.Request(f"http://127.0.0.1:{ce.PORT}/v1/chat/completions", json.dumps(body).encode(),
                                         {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
            t0 = time.time()
            d = json.load(urllib.request.urlopen(req, timeout=900))
            text = d["choices"][0]["message"]["content"]
            got = dict(l.replace("`", "").replace("*", "").strip("- ").split(":", 1) for l in text.splitlines() if ":" in l)
            rows.append({"doc": k, "prompt": d["usage"]["prompt_tokens"], "s": round(time.time() - t0, 1),
                         "right": sum(got.get(n, "").strip() == v for n, v in facts.items()), "text": text, "facts": facts})
            print(q, k, rows[-1]["prompt"], "tokens,", rows[-1]["right"], "of 20", flush=True)
    finally:
        ce.stop(srv, q)
    (OUT / f"{q}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


def report() -> None:
    for p in sorted(OUT.glob("*.jsonl")):
        v = [json.loads(l) for l in p.open()]
        print(p.stem, [(r["prompt"], f"{r['right']}/20") for r in v])


if __name__ == "__main__":
    a = sys.argv[1:]
    run(a[1]) if a[:1] == ["run"] and len(a) == 2 else report() if a == ["report"] else sys.exit(__doc__)
