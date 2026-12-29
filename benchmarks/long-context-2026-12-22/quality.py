#!/usr/bin/env python3
"""Quality of a quant on a fixed 5,000-token text set (code, docs, English, multilingual, agent transcript).

Drives the engine's own tools/quant_quality.py: teacher-forced, so every quant scores the same tokens.
The GPU must be free; run it through `run_clean.py quality`, which handles the live container.
Usage: quality.py run QUANT [auto]     -> quality/QUANT[_gpu].tsv   (auto = experts on the GPU, as in production)
       quality.py compare REF RUN...   -> KL and top-1 agreement against REF, and perplexity of each
"""
import json
import subprocess
import sys
import time
from pathlib import Path

import run_matrix as rm

OUT = rm.HERE / "quality"
TOOL = rm.AVALANCHE / "src/terminal/tools/quant_quality.py"
DROP = {"--tokens-file", "--max-new", "--profile-dummy"}


def run(q: str, gpu: str | None = None) -> int:
    OUT.mkdir(exist_ok=True)
    name = q + ("_gpu" if gpu else "")
    base, _, setting = q.partition("+")   # I2M+v42: a setting of code_eval.py
    import code_eval as ce
    c = rm.variant(base, **json.loads(json.dumps(ce.SETTINGS[setting.split(".")[0]])))
    libs = c.pop("libs", None)
    cmd, _ = rm.build_cmd(base, 32, c)
    tool = ce.B42 / "src-ours/terminal/tools/quant_quality.py" if setting.startswith("v42") else TOOL
    args, i = [], 1
    while i < len(cmd):
        if cmd[i] in DROP:
            i += 2
        elif cmd[i] == "--greedy":
            i += 1
        else:
            args.append(cmd[i])
            i += 1
    cfg = OUT / f"{name}.config.json"
    cfg.write_text(json.dumps({"exe": cmd[0], "args": args, "env": {**rm.COMMON_ENV, **c["env"], **({"LD_LIBRARY_PATH": libs} if libs else {})}}, indent=1))
    t0 = time.time()
    r = subprocess.run([sys.executable, str(tool), "run", "--config", str(cfg), "--out", str(OUT / f"{name}.tsv"),
                        *(["--gpu-experts", gpu] if gpu else [])], timeout=2400)
    rm.log(f"quality {name}: rc={r.returncode} in {time.time() - t0:.0f} s")
    return r.returncode


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) >= 2 and a[0] == "run":
        sys.exit(run(a[1], a[2] if len(a) > 2 else None))
    if len(a) >= 3 and a[0] == "compare":
        sys.exit(subprocess.run([sys.executable, str(TOOL), "compare", "--segments",
                                 *(str(OUT / f"{x}.tsv") for x in a[1:])]).returncode)
    sys.exit(__doc__)
