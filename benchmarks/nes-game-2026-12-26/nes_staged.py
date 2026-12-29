#!/usr/bin/env python3
"""nes_staged.py LABEL MINUTES (stage by stage, each with a play test, kit_staged/check.py; from nes_agent.py): the live engine (port 8090) builds the NES game of kit/BRIEF.md alone, in a sandbox without network.

work/LABEL/ holds what it made, runs/LABEL.jsonl every message, runs/LABEL.json the totals. Same prompt, tools and time for every engine.
"""
import base64
import io
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

H = Path(__file__).resolve().parent
KEY = re.search(r'^API_KEY=["\']?([^"\'\n]+)', Path("/home/tonym/Projects/strata-avalanche/.env").read_text(), re.M).group(1)
LABEL, MINUTES = sys.argv[1], float(sys.argv[2])
W = H / "work" / LABEL
LIMIT, KEEP = 80000, 25000   # above LIMIT tokens in use, only the newest KEEP tokens of turns stay, with the notes and the file list


def fn(name: str, text: str, **props) -> dict:
    return {"type": "function", "function": {"name": name, "description": text, "parameters": {
        "type": "object", "properties": {k: {"type": "string", "description": v} for k, v in props.items()}, "required": list(props)}}}


TOOLS = [
    fn("write_file", "Create or overwrite a file in /work.", path="path, relative to /work", content="the whole content"),
    fn("edit_file", "Replace old_text, which must occur exactly once in the file, by new_text.", path="path", old_text="text now in the file", new_text="replacement"),
    fn("read_file", "Read a text file (at most 24,000 characters from the given line on).", path="path", from_line="first line, 1 for the start"),
    fn("run", "Run a bash command in /work (120 s at most, no network). Returns the exit code and the output.", command="the command"),
    fn("look", "Look at PNG pictures, for example screenshots by nesrun.py. Up to 6 are shown side by side.", paths="paths separated by spaces"),
    fn("finish", "Say that the present stage is done. The play test runs; when it passes you get the next stage.", summary="what works and what does not"),
]


def inside(p: str) -> Path:
    q = (W / p.removeprefix("/work/")).resolve()
    if not q.is_relative_to(W.resolve()):
        raise ValueError("the path is outside /work")
    return q


def run(cmd: str) -> str:
    box = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv", "--setenv", "PATH", "/usr/bin", "--setenv", "HOME", "/work", "--ro-bind", "/usr", "/usr",
           "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib", "/lib64", "--ro-bind", "/etc/ld.so.cache", "/etc/ld.so.cache",
           "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--ro-bind", str(H / "kit_staged"), "/kit", "--bind", str(W), "/work", "--chdir", "/work",
           "prlimit", "--as=8589934592", "--nproc=2000", "bash", "-c", cmd]
    try:
        r = subprocess.run(box, capture_output=True, timeout=120, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return "stopped: longer than 120 s"
    o = (r.stdout + r.stderr).decode(errors="replace")
    return f"exit code {r.returncode}\n" + (o if len(o) < 9000 else o[:4500] + "\n... cut ...\n" + o[-4500:])


def tool(name: str, a: dict) -> tuple[str, str | None]:
    """(text, picture as data URL)"""
    if name == "write_file":
        p = inside(a["path"])
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(a["content"])
        return f"wrote {len(a['content'])} characters", None
    if name == "read_file":
        t = inside(a["path"]).read_text(errors="replace").split("\n")
        return "\n".join(t[max(0, int(a.get("from_line") or 1) - 1):])[:24000], None
    if name == "edit_file":
        p = inside(a["path"])
        t = p.read_text()
        if t.count(a["old_text"]) != 1:
            return f"error: old_text occurs {t.count(a['old_text'])} times, expected exactly 1", None
        p.write_text(t.replace(a["old_text"], a["new_text"]))
        return "ok", None
    if name == "run":
        return run(a["command"]), None
    if name == "look":
        ims = [Image.open(inside(p)).convert("RGB") for p in a["paths"].split()[:6]]
        ims = [i.resize((i.width * 2, i.height * 2), 0) if i.width <= 256 else i for i in ims]
        cols = min(3, len(ims))
        w, h = max(i.width for i in ims), max(i.height for i in ims)
        s = Image.new("RGB", (cols * (w + 8), -(-len(ims) // cols) * (h + 8)), (255, 0, 255))
        for k, i in enumerate(ims):
            s.paste(i, (k % cols * (w + 8), k // cols * (h + 8)))
        s.thumbnail((1600, 1600))
        b = io.BytesIO()
        s.save(b, "PNG")
        return f"{len(ims)} picture(s) follow, left to right, top to bottom", "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()
    raise ValueError(f"no tool named {name}")


def chat(msgs: list) -> dict:
    b = {"model": "eval", "temperature": 0.6, "top_p": 0.95, "top_k": 20, "max_tokens": 16000, "messages": msgs, "tools": TOOLS, "chat_template_kwargs": {"enable_thinking": True}}
    r = urllib.request.Request("http://127.0.0.1:8090/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json", "Authorization": f"Bearer {KEY}"})
    return json.load(urllib.request.urlopen(r, timeout=900))


def size(ms: list) -> int:
    """A rough token count; the caller corrects it with the engine's own count."""
    return sum(1500 if isinstance(m.get("content"), list) else len(json.dumps(m)) // 3 for m in ms)


STAGES = ["TITLE AND LOOP. A title screen with the name of your game (at least 3 colours); START goes to state 1 with another, still simple picture. The frame counter $F0 must run in "
          "every state. Begin with `cp /kit/start/* /work/`.",
          "ONE CAVE VIEW. After START show one still picture of a cave corridor in 3D: floor, ceiling and side walls that run to a vanishing point, a dark or bright depth in the "
          "middle, stone and snow textures, at least 4 colours. Draw it with a Python script that cuts it into tiles. Look at the screenshot: a person must see a cave at once.",
          "WALKING AND TURNING. The map (at least 12 areas) as a grid; every reachable cell and direction shows its own view. Up/down walk a cell, left/right turn, walls stop her. "
          "Views change without garbage on the screen. Test long and random button scripts, with pauses between the buttons.",
          "THE HEROINE. A sprite figure of at least 16x24 pixels seen from behind in the lower middle, with standing and walking pictures; A makes her jump.",
          "ENEMIES AND HEALTH. At least two kinds of animals that come closer and grow; B shoots them; they hurt her; a health bar on the screen; medkits; game over with restart. "
          "Also write /work/fight.txt (a button script that kills an enemy) and /work/hurt.txt (she gets hurt until game over).",
          "THE STAGE. A pit that must be jumped, a switch that opens a gate, an exit door with a STAGE CLEAR screen. Also write /work/win.txt: a button script from the title to STAGE CLEAR; its way leads through at least 12 cells."]
STAGE_TOKENS = 130000   # more than this in one stage ends the run
stage, begun, stages = 1, 0, []


def order() -> dict:
    return {"role": "user", "content": f"STAGE {stage} OF {len(STAGES)}: {STAGES[stage - 1]}\nCheck it yourself with: python3 /kit/check.py game.nes {stage}   Then call finish."}


def compact(msgs: list, room: int) -> list:
    """The two first messages, the model's own notes and file list, and the newest whole turns that fit into about `room` tokens."""
    turns: list[list] = []
    for m in msgs[2:]:
        if m["role"] == "assistant":
            turns.append([m])
        elif turns:
            turns[-1].append(m)
    keep, used = [], 0
    for t in reversed(turns):
        n = size(t)
        if used + n > room:
            break
        keep.insert(0, t)
        used += n
    files = "\n".join(f"{p.stat().st_size:8d} {p.relative_to(W)}" for p in sorted(W.rglob("*")) if p.is_file() and p.suffix != ".png")[:3000]
    notes = (W / "NOTES.md").read_text(errors="replace")[:9000] if (W / "NOTES.md").exists() else "(there is no NOTES.md yet)"
    return [*msgs[:2], {"role": "user", "content": f"[Older messages were removed to make room. Your files now:]\n{files}\n\n[Your NOTES.md:]\n{notes}\n\nGo on from here; "
                        "read a file before you change it."}, order(), *(m for t in keep for m in t)]


W.mkdir(parents=True)
(H / "runs").mkdir(exist_ok=True)
log = (H / "runs" / f"{LABEL}.jsonl").open("w")
msgs = [{"role": "system", "content": "You are an expert NES programmer who works alone and carefully, only through the tools. Work in small steps: get a tiny ROM on the screen first, "
         "test every step in the emulator, look at the screenshots, and keep a working game.nes at all times. Keep NOTES.md up to date (design, memory map, what is "
         "done, what is next): older messages are shortened when the conversation gets long, so your files and notes are your memory."},
        {"role": "user", "content": (H / "kit_staged/BRIEF.md").read_text() + f"\n\nNobody can answer questions."}, order()]
r = {"label": LABEL, "turns": 0, "tokens": 0, "calls": {}, "errors": 0, "cut_off": 0, "shortened": 0, "repeats": 0, "end": "time", "wait_model_s": 0.0, "wait_tools_s": 0.0}
t0, nudges, recent = time.time(), 0, []
BUDGET = int(os.environ.get("NES_TOKENS", 0))   # the same amount of writing for a slower model: the minutes shown then follow the tokens written; three times the minutes at most


def secs() -> float:
    """Seconds left as the model is told."""
    if BUDGET:
        return MINUTES * 60 * (1 - r["tokens"] / BUDGET) if time.time() - t0 < MINUTES * 180 else 0
    return MINUTES * 60 - (time.time() - t0)


while (left := secs()) > 0:
    t = time.time()
    try:
        d = chat(msgs)
    except urllib.error.HTTPError as e:
        r["end"] = f"http {e.code}: {e.read()[:300]!r}"
        r["errors"] += 1
        if r["errors"] >= 40:
            break
        if e.code >= 500:   # the engine fell over: wait for it and send the same chat again
            time.sleep(30)
            continue
        msgs = compact(msgs, KEEP // 2)
        r["shortened"] += 1
        continue
    r["wait_model_s"] += time.time() - t
    c, m = d["choices"][0], d["choices"][0]["message"]
    r["turns"] += 1
    r["tokens"] += d["usage"]["completion_tokens"]
    r["cut_off"] += c["finish_reason"] == "length"
    m = {k: v for k, v in m.items() if v is not None}
    log.write(json.dumps({"t": round(time.time() - t0), "usage": d["usage"], "message": m}) + "\n")
    log.flush()
    msgs.append({k: v for k, v in m.items() if k != "reasoning_content"})
    calls, done, pics, passed = m.get("tool_calls") or [], False, [], False
    if not calls:
        nudges += 1
        if nudges > 8:
            r["end"] = "stopped calling tools"
            break
        cut = "Your reply was cut off at 16,000 tokens before any tool call: work in smaller steps. " if c["finish_reason"] == "length" else ""
        msgs.append({"role": "user", "content": cut + f"Continue with a tool call, or call finish if the stage is complete."})
        continue
    nudges = 0
    sig = json.dumps([(x["function"]["name"], x["function"]["arguments"]) for x in calls])
    recent = [*recent[-11:], sig]
    same = recent.count(sig)
    t = time.time()
    for x in calls:
        n = x["function"]["name"]
        r["calls"][n] = r["calls"].get(n, 0) + 1
        try:
            a = json.loads(x["function"]["arguments"] or "{}")
            if n == "finish":
                res, pic = run(f"cd /work && make 2>&1 | tail -5; python3 /kit/check.py game.nes {stage}"), None
                r["finish_calls"] = r.get("finish_calls", 0) + 1
                passed = "ALL CHECKS PASSED" in res
                if passed:
                    stages.append({"stage": stage, "tokens": r["tokens"] - begun, "minutes": round((time.time() - t0) / 60, 1), "summary": a.get("summary")})
                    (W / f"stage{stage}.nes").write_bytes((W / "game.nes").read_bytes())
            else:
                res, pic = tool(n, a)
        except Exception as e:  # noqa: BLE001 - the model gets every error as text
            res, pic = f"error: {type(e).__name__}: {e}", None
            r["errors"] += 1
        pics += [pic] if pic else []
        msgs.append({"role": "tool", "tool_call_id": x["id"], "content": f"{res}"})
        log.write(json.dumps({"tool": n, "result": res[:3000]}) + "\n")
    if pics:
        msgs.append({"role": "user", "content": [{"type": "text", "text": "The pictures:"}, *({"type": "image_url", "image_url": {"url": p}} for p in pics)]})
    if same >= 3:   # both engines get the same help out of a loop
        r["repeats"] += 1
        if same >= 5:
            msgs, recent = compact(msgs, 0), []
        msgs.append({"role": "user", "content": f"You have now made exactly this tool call {same} times. It gives the same result. Do something different: go on with the next part of the game."})
    r["wait_tools_s"] += time.time() - t
    if passed:
        if stage == len(STAGES):
            r["end"] = "all stages passed"
            break
        stage, begun, recent = stage + 1, r["tokens"], []
        msgs = compact(msgs, 0)   # each stage begins with the brief, the notes, the files and its order
        continue
    if r["tokens"] - begun > STAGE_TOKENS:
        r["end"] = f"stage {stage} not passed within {STAGE_TOKENS} tokens"
        break
    if d["usage"]["total_tokens"] > LIMIT:
        msgs = compact(msgs, int(KEEP * min(1.0, size(msgs) / d["usage"]["total_tokens"])))
        r["shortened"] += 1
r["stages"], r["reached"] = stages, stage
r["minutes"] = round((time.time() - t0) / 60, 1)
(H / "runs" / f"{LABEL}.json").write_text(json.dumps(r, indent=1) + "\n")
print(json.dumps(r))
