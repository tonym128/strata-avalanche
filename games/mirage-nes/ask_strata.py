#!/usr/bin/env python3
"""ask_strata.py: ask Tony's live Strata engine (via dashd proxy 127.0.0.1:8091) to write/fix a single file cleanly."""
import json, re, sys, time, urllib.request
from pathlib import Path

CFG = json.loads(Path("/home/tonym/Projects/strata/docker/strata-qwen4/data/run/config.json").read_text())
KEY = CFG.get("api_key", CFG.get("apiKey", ""))
MODEL = CFG.get("model_name", "qwen4-35b-a3b")
USAGE_LOG = Path("/home/tonym/Projects/strata/games/mirage-nes/strata_usage.jsonl")

def ask(label: str, system: str, user: str, max_tokens: int = 16384, temp: float = 0.2, think: bool = True) -> str:
    body = {
        "model": MODEL,
        "temperature": temp,
        "max_tokens": max_tokens,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "chat_template_kwargs": {"enable_thinking": think},
    }
    req = urllib.request.Request(
        "http://127.0.0.1:8091/v1/chat/completions",
        json.dumps(body).encode(),
        {"Content-Type": "application/json", "Authorization": f"Bearer {KEY}", "User-Agent": "mirage-nes-coder/1.0"},
    )
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=600) as r:
        d = json.loads(r.read())
    dt = time.time() - t0
    u = d.get("usage", {})
    p_tok = u.get("prompt_tokens", 0)
    c_tok = u.get("completion_tokens", 0)
    details = u.get("completion_tokens_details") or {}
    r_tok = details.get("reasoning_tokens", 0)
    rec = {"label": label, "ts": time.time(), "prompt_tokens": p_tok, "completion_tokens": c_tok, "reasoning_tokens": r_tok, "seconds": round(dt, 2), "tok_s": round(c_tok / max(dt, 0.01), 1)}
    with USAGE_LOG.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    print(f"[strata:{label}] in={p_tok} out={c_tok} reas={r_tok} in {dt:.1f}s ({rec['tok_s']} tok/s)", flush=True)
    return d["choices"][0]["message"]["content"]

def extract_code(text: str) -> str:
    blocks = re.findall(r"```[a-zA-Z0-9_+-]*\n(.*?)```", text, flags=re.S)
    if blocks:
        return max(blocks, key=len)
    return text

if __name__ == "__main__":
    out_path = Path(sys.argv[1])
    prompt_path = Path(sys.argv[2])
    label = sys.argv[3] if len(sys.argv) > 3 else out_path.name
    sys_msg = (
        "You are an expert NES 6502 (ca65/ld65) and Python pixel-art/level engineer. "
        "Output ONLY a single fenced code block containing the complete, runnable file. "
        "No prose, no placeholders, no TODOs."
    )
    ans = ask(label, sys_msg, prompt_path.read_text(), max_tokens=16384, temp=0.2, think=False)
    code = extract_code(ans)
    out_path.write_text(code)
    print(f"[wrote] {out_path} ({len(code)} bytes, {code.count(chr(10))+1} lines)", flush=True)
