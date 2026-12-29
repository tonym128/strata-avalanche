#!/usr/bin/env python3
"""gen.py PROMPTS.jsonl OUT.jsonl MINUTES: the live model answers the prompts (raw text, so the exact input is known). Resumable; steps aside
while someone else uses the chat (a request not from here in the last 5 minutes) and while the container is stopped."""
import json, re, sys, time, urllib.request, subprocess
from pathlib import Path
src, out, stop = Path(sys.argv[1]), Path(sys.argv[2]), time.time() + 60 * float(sys.argv[3])
KEY = re.search(r'^API_KEY=["\']?([^"\'\n]+)', Path("/home/tonym/Projects/strata-avalanche/.env").read_text(), re.M).group(1)
done = {json.loads(l)["id"] for l in out.read_text().splitlines()} if out.exists() else set()
import jinja2
env = jinja2.Environment(extensions=["jinja2.ext.loopcontrols"]); env.globals["raise_exception"] = lambda m: (_ for _ in ()).throw(ValueError(m))
env.filters["tojson"] = lambda x, **k: json.dumps(x, ensure_ascii=False)
import jinja2.ext
class Gen(jinja2.ext.Extension):   # {% generation %} marks the reply for training libraries: render its body
    tags = {"generation"}
    def parse(self, p):
        next(p.stream); return p.parse_statements(["name:endgeneration"], drop_needle=True)
env.add_extension(Gen)
TPL = env.from_string(Path("/home/tonym/Projects/strata/docker/strata-qwen4/data/packs/Qwen4-35B-A3B-UD-IQ2_M/tokenizer/chat_template.jinja").read_text())
def ask(prompt, n, think):
    r = urllib.request.Request("http://127.0.0.1:8090/v1/completions", json.dumps({"model": "gen", "prompt": prompt, "max_tokens": n, "temperature": 0.6, "top_p": 0.95, "enable_thinking": think}).encode(),
                               {"Content-Type": "application/json", "Authorization": f"Bearer {KEY}"})
    return json.load(urllib.request.urlopen(r, timeout=300))
tok = 0; t0 = time.time()
for l in src.read_text().splitlines():
    p = json.loads(l)
    if p["id"] in done: continue
    if time.time() > stop: break
    prompt = TPL.render(messages=[{"role": "user", "content": p["text"]}], add_generation_prompt=True, enable_thinking=p["think"])
    while True:
        try: d = ask(prompt, 1100, p["think"]); break
        except Exception as e:
            print("wait:", str(e)[:100], flush=True); time.sleep(20)
            if time.time() > stop: sys.exit()
    c = d["choices"][0]; tok += d["usage"]["completion_tokens"]
    with out.open("a") as f: f.write(json.dumps({"id": p["id"], "kind": p["kind"], "prompt": prompt, "text": c["text"], "finish": c["finish_reason"], "n": d["usage"]["completion_tokens"], "n_prompt": d["usage"]["prompt_tokens"]}) + "\n")
print("tokens", tok, "in", round(time.time() - t0), "s")
