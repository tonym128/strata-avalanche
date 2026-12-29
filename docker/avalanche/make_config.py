"""Write the Strata-Avalanche run config (RX 9070 XT gfx1201 champion defaults) from env vars to stdout."""
import json
import os
import shlex

E = os.environ.get

extra_args = shlex.split(E("EXTRA_ARGS", ""))
head_gguf = E("RESOLVED_HEAD_GGUF", "")
if head_gguf and "--native-head-gguf" not in extra_args:
    extra_args.extend(["--native-head-gguf", head_gguf])

args = [
    "--pack", E("PACK"),
    "--native", E("GGUF"),
    "--expert-cache", E("EXPERT_CACHE", "auto"),
    "--prefill", E("PREFILL", "auto"),
    "--max-context", E("MAX_CONTEXT", "131072"),
    "--kv", E("KV", "k8v4"),
    "--prompt-cache-spread",
    "--kv-resident", E("KV_RESIDENT", "32768"),
    "--pcie-frac", E("PCIE_FRAC", "0"),
    "--conversation-cache-mib", E("CONVERSATION_CACHE_MIB", "3584"),
    "--conversation-cache-min-tokens", "2000",
    "--vram-reserve-mib", E("VRAM_RESERVE_MIB", "512"),
    "--resident-budget-gib", E("RESIDENT_BUDGET_GIB", "19"),
    "--conversation-cache-min-free-mib", "8192",
    "--expert-profile", "/data/run/qwen4-35b-learned-profile.bin",
    "--expert-profile-save", "/data/run/qwen4-35b-learned-profile.bin",
    "--mtp", E("MTP"),
    "--spec", E("SPEC", "3"),
] + extra_args

env = {
    "STRATA_ROUTE_TAIL_SKIP": "0",
    "STRATA_HIPBLASLT_TABLE": "on",
    "STRATA_ROUTE_WIN": "1",
    "STRATA_PLE_AUTO_RAM": "1",
    "STRATA_PF_FEWROWS": "1",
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
    "backend": "hip",
    "min_free_vram_mib": int(E("MIN_FREE_VRAM_MIB", "0")),
    "gpu": 0,
    "gpus_asked": True,
    "host": "0.0.0.0",
    "api_key": E("API_KEY"),
    "drafting": E("DRAFTING", "mtp"),   # "manual" with --draft dflash2 in EXTRA_ARGS: any other mode replaces the draft arguments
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
