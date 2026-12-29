"""Write the Strata run config (the fork's configs/rdna4-16gb-q4_k_xl.json) from the environment, to stdout.

The engine flags are the fork's 16 GB RX 9070 XT ones; the env vars below change the ones worth tuning.
Vision: with MMPROJ set (the mmproj file, relative to the models folder), the engine takes images and strata-vision reads
them on the CPU (VISION_THREADS threads, VISION_MAX_TOKENS image tokens at most); without it, text only.
"""
import json
import os
import shlex

E = os.environ.get

args = [
    "--pack", E("PACK"),
    "--native", E("GGUF"),
    "--expert-cache", "auto",
    "--prefill", "auto",
    "--max-context", E("MAX_CONTEXT", "262144"),
    "--kv", E("KV", "int8"),
    "--prompt-cache-spread",
    "--kv-resident", E("KV_RESIDENT", "32768"),
    "--pcie-frac", "0",
    "--conversation-cache-mib", E("CONVERSATION_CACHE_MIB", "3584"),
    "--conversation-cache-min-tokens", "2000",
    # the fork uses 1100; raise it (e.g. 2048-3072) if this card also drives your desktop
    "--vram-reserve-mib", E("VRAM_RESERVE_MIB", "1100"),
    "--resident-budget-gib", E("RESIDENT_BUDGET_GIB", "39.5"),
    "--conversation-cache-min-free-mib", "8192",
    "--expert-profile", "/data/run/qwen4-35b-learned-profile.bin",
    "--expert-profile-save", "/data/run/qwen4-35b-learned-profile.bin",
    "--mtp", E("MTP"),
    "--spec", E("SPEC", "3"),
] + shlex.split(E("EXTRA_ARGS", ""))

env = {
    "STRATA_ROUTE_TAIL_SKIP": "0",
    "STRATA_HIPBLASLT_TABLE": "on",
    "STRATA_ROUTE_WIN": "1",
}
env.update(dict(kv.split("=", 1) for kv in shlex.split(E("STRATA_ENV", ""))))

cfg = {
    "exe": "/opt/strata/engine/strata",
    "args": args,
    "cwd": "/opt/strata/src/terminal",
    "tokenizer": f"{E('PACK')}/tokenizer",
    "model_name": E("MODEL_NAME", "qwen4-35b-a3b"),
    "log": "/data/run/engine.log",
    "lib_dirs": ["/opt/strata/engine"],
    "port": 8090,
    "env": env,
    "backend": "hip",  # AMD: without it the server can't read the card's free VRAM, and min_free_vram_mib does nothing
    "min_free_vram_mib": int(E("MIN_FREE_VRAM_MIB", "0")),
    "gpu": 0,
    "gpus_asked": True,
    "host": "0.0.0.0",
    "api_key": E("API_KEY"),
    "drafting": "mtp",
    "open_browser": False,
}
if E("MMPROJ"):
    args.append("--vision")
    cfg["vision"] = {
        "exe": "/opt/strata/engine/strata-vision",
        "mmproj": f"/models/{E('MMPROJ')}",
        "model": E("GGUF"),
        "threads": int(E("VISION_THREADS", "8")),
        "max_tokens": int(E("VISION_MAX_TOKENS", "1024")),
    }

print(json.dumps(cfg, indent=1))
