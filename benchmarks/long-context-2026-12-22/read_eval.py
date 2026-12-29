#!/usr/bin/env python3
"""read_eval.py SETTING...: reading speed on fresh 14k and 62k prompts (two each) and the reply after them (the GPU must be free). Prints a text hash."""
import hashlib, json, re, sys, urllib.request
import code_eval as ce
D = ce.rm.HERE.parents[1] / "build-42/src-ours/docs"; raw = (D / "DETAILS.md").read_text() + (D / "SETTINGS.md").read_text()
def ask(key, t):
    b = {"model": "eval", "temperature": 0, "max_tokens": 300, "messages": [{"role": "user", "content": t}], "chat_template_kwargs": {"enable_thinking": False}}
    r = urllib.request.Request(f"http://127.0.0.1:{ce.PORT}/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    return json.load(urllib.request.urlopen(r, timeout=300))["choices"][0]["message"]["content"]
for q in sys.argv[1:]:
    ce.OUT.mkdir(exist_ok=True); srv, key = ce.start(q); log = ce.OUT / f"{q}.engine.log"; h = hashlib.sha256()
    try:
        ce.wait_ready(srv, q); ask(key, "hi")
        for n, off in ((60000, 0), (60000, 60000), (240000, 0), (240000, 120000)):   # different starts: nothing is reused
            h.update(ask(key, f"Notes from {off}.\n" + raw[off:off + n] + "\n\nSummarise these notes in ten bullet points.").encode())
    finally: ce.stop(srv, q)
    print(q, h.hexdigest()[:10]); [print("  ", *x) for x in re.findall(r"prompt (\d{4,}) tokens = (\d+) reused \+ (\d+) read in (\d+) ms \((\S+) tok/s\), (\d+) generated in (\d+) ms .*?drafts accepted (\d+ of \d+)", log.read_text(errors="replace"))]
