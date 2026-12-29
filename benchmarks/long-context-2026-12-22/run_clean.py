#!/usr/bin/env python3
"""Clean-CPU benchmark windows (TODO.md tasks 3, 4 and 6).

Stages (512 greedy tokens, order reversed every other rep):
  quant   Q3 vs Q4 at 128k, champion presets, 4 reps                         8 runs
  low     Q3 vs Q4 vs UD-IQ2_S vs UD-IQ2_XS at 128k, 4 reps                 16 runs (covers `quant`)
  quality KL and perplexity of Q4, Q3, UD-IQ2_S, UD-IQ2_XS on fixed text (quality.py)
  scan    the same for UD-IQ2_M and the five one-block mixes
  code    HumanEval through the real server for UD-IQ2_S, UD-Q3_K_XL, UD-IQ2_M (code_eval.py)
  agent   20 bug-fixing sessions with tool calls for UD-IQ2_M, UD-Q3_K_XL, UD-IQ2_S (agent_eval.py)
  atune   the agent sessions again on an idle CPU: Q3 control, UD-IQ2_M draft and lookup settings (~10 min each)
  recall  facts hidden in 100k tokens, UD-IQ2_M and Q3 (recall_eval.py)
  host    Q3 and UD-IQ2_M at 128k under power-saver, and with six busy processes, 3 reps    12 runs (controls: L_)
  fit     UD-IQ2_M at 128k: does every expert fit, with 512 and 256 MiB kept free, 3 reps       6 runs
  final   UD-IQ2_M at 128k, 256 MiB kept free: draft, lookup and K/V format, 3 reps          12 runs (control: F2_..._res256)
  trace   GPU kernel trace of UD-IQ2_M at 32k (trace/TR_*)                                      1 run
  launch  UD-IQ2_M at 32k, production settings: engine switches that cut GPU launches, 2 reps   24 runs
  combo   the switches that helped in `launch`, combined, 4 reps                                20 runs
  trace2  kernel traces of base, LFUSE and MMVF_ROWS                                            3 runs
  merge   the engine patch that merges launches for this model: base, both halves, each half     12 runs; `mtrace`: its 2 traces
  layout  kernel layouts for the dense projections, on top of the gate merge, 2 reps            16 runs
  long    decode at ~100k over 3 texts x 6 tasks: Q3 and UD-IQ2_M (spec 4 and 3), all with MMVF_ROWS (long_eval.py)
  minp    the agent sessions again: wider draft windows that stop when the draft layer is unsure (--spec-min-p)
  dvquick drafting over fewer tokens at 32k, fixed text, 2 reps                              8 runs, ~7 min
  onewave single-wave kernel for the shared expert's short rows, on top of the token list    6 runs, ~5 min
  dpp     register lane swaps: two engine builds, all of today's switches, 5 reps                10 runs, ~10 min
  mtpwin  how far back the draft layer looks (--mtp-window, default 32768), 32k and 128k      10 runs, ~15 min
  mtpwin2 repeat of the 128k default and 8192 look-back, 2 reps                              4 runs, ~9 min
  pad     one extra empty workgroup at slow launch sizes, with and without the merged pair   9 runs, ~9 min
  pad2    the same with 2,048 generated tokens, for steadier times                          9 runs, ~10 min
  stock   agent sessions: original Strata against the live setup and the next image, repeats  6 runs, ~30 min (AGENT_TASKS=10)
  stockfix original Strata, the live setup and the next image on one fixed 32k text, 2,048 tokens  8 runs, ~8 min
  stockmax original Strata with every one of our switches and flags it knows, against the live image
  now     current Strata (v0.2.42 package): plain and with all our settings, against ours    6 runs, ~7 min
  rd42    v0.2.42 with our kernels: K/V format and how much of it stays in VRAM                 6 runs, ~5 min
  ck42    v0.2.42, int8 K/V: prompt chunk size and the hipBLASLt table                        6 runs, ~4 min
  lib42   v0.2.42: our build, the official package, and our build on the package's ROCm        4 runs, ~3 min
  ag42    agent sessions on v0.2.42 with our kernels                                           2 runs, ~10 min (AGENT_TASKS=10)
  sw42    v0.2.42 with our kernels, its newer decode defaults switched off one at a time       9 runs, ~8 min
  src42   v0.2.42 built here: plain, with our kernels, and without its fast hyper-connection read  6 runs, ~6 min
  nowfit  current Strata made to fit every expert (no packed copies), against ours             4 runs, ~5 min
  spec5   agent sessions on the live image with 4 drafts a round instead of 3                3 runs, ~15 min (AGENT_TASKS=10)
  examref EXAM_MIN minutes of MMLU-Pro each: Q8_0 on llama.cpp, and IQ2_M there as a control
  dvocab  the agent sessions: drafting over fewer tokens, and the engine's own defaults (STRATA_BIN=build-exp)
  exam    quality loss: 1,200 MMLU-Pro questions and 150 hard maths problems per model (exam_eval.py)
  tune    UD-IQ2_S at 32k, code and copy-heavy prompts: draft count and lookup window, 3 reps  30 runs
  kv      UD-IQ2_S at 128k: K/V format and K/V kept in VRAM, 3 reps                            12 runs
  knobs   Q3 128k: base, --lookup-max-t 12, spec=4, kv=q4_0, 4 reps          16 runs
  edit    copy-heavy 32k prompt: base vs --lookup-max-t 12, 4 reps            8 runs
Every run carries the production flag STRATA_QFUSE=1 (ROUTE_WIN=1 is in run_matrix.COMMON_ENV).

The live container is stopped only once the CPU is idle, and is always started again. The power profile is set to
performance for the window and restored afterwards. A run whose CPU pool was slowed (except in `host`, where that
is the point) is repeated once with the suffix _x1, at most MAX_RETRIES per window.
`touch clean_abort` stops between runs. Labels already in results.jsonl are skipped.

Usage: run_clean.py STAGE [--check]
"""
from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import host_state
import run_flags as rf
import run_matrix as rm

ABORT = HERE / "clean_abort"
MAX_RETRIES = 4
CHAT_IDLE = "10m"
# request activity in the server log; its start-up lines ("Drafting", "the model unloads after") are not chat
RE_CHAT = re.compile(r"\[strata\] (thinking|answering|done|reading the prompt|writing a tool|loading|still starting|starting)")
IDLE_WAIT_S = 6 * 3600  # before the container stops, so waiting costs nothing
QUALITY = {"quality": "quality", "code": "code_eval", "agent": "agent_eval", "recall": "recall_eval", "long": "long_eval", "exam": "exam_eval", "draft": "drafter_eval"}  # stages that measure answers, not speed
QF = {"STRATA_QFUSE": "1"}
BIN = HERE.parents[1] / "build-exp/bin"  # fixed copies of engine builds
B42 = HERE.parent.parent / "build-42/bin"   # v0.2.42 from source: strata-42plain, strata-42ours (+ our kernels)
V42 = "/tmp/claude-1000/s/470515779898/scratchpad/v0242/x/strata"   # official rx9070 package of Strata v0.2.42, checksum verified
ALL = {"reserve": 256, "spec": 4, "extra": ["--mtp-draft-vocab", str(rm.PROMPTS / "draft_vocab_qwen4.bin")],  # everything proven on 2026-12-25
       "env": {**QF, "STRATA_MMVF_ROWS": "1", "STRATA_LFUSE": "1", "STRATA_LFUSE_PAIR": "0", "STRATA_MMVQ_ONEWAVE": "2"}}
FIT42 = {**ALL["env"], "STRATA_GRID_PAD": "1", "STRATA_LFUSE_PAIR": "1",   # v0.2.42 with room for every expert
         "STRATA_Q8_PACKED": "0", "STRATA_Q6_PACKED": "0", "STRATA_Q45_PACKED": "0"}
BEST42 = {**FIT42, "STRATA_GDN_SPLIT": "0", "STRATA_HIP_FAST_DEC": "0"}   # stage sw42: both cost decode time on this card
DF2 = ["--draft", "dflash2", "--draft-model", str(HERE.parent.parent / "build-42/dflash2/qwen4-35b-a3b-dflash2.q4_0.pack"), "--draft-tap", "block-input"]
B44 = HERE.parent.parent / "build-44/bin"   # v0.2.44 plain, each of our changes alone, all together
UP44 = {"lane-swaps": {}, "one-wave": {"STRATA_MMVQ_ONEWAVE": "2"}, "kquant-pair": {}, "route-gate": {"STRATA_ROUTE_GATE": "1"}, "all": {"STRATA_MMVQ_ONEWAVE": "2", "STRATA_ROUTE_GATE": "1"}}
# stage: (reps, [(label, quant, config changes, host condition)])
STAGES = {
    "quant": (4, [("K_Q3_128k_base", "Q3", {}, {}), ("K_Q4_128k_base", "Q4", {}, {})]),
    "low": (4, [("L_Q3_128k_base", "Q3", {}, {}), ("L_I2S_128k_base", "I2S", {}, {}),
                ("L_I2XS_128k_base", "I2XS", {}, {}), ("L_Q4_128k_base", "Q4", {}, {})]),
    "quality": (1, [(f"QL_{q}", q, {}, {"quality": True}) for q in ("Q4", "Q3", "I2S", "I2XS")]),
    "code": (1, [(f"CE_{q}", q, {}, {"code": True}) for q in ("I2S", "Q3", "I2M")]),
    "agent": (1, [(f"AG_{q}", q, {}, {"agent": True}) for q in ("I2M", "Q3", "I2S")]),
    "atune": (1, [(f"AT_{q}", q, {}, {"agent": True, "timed": True}) for q in (
        "I2M+res256", "Q3+clean", "I2M+lookup12", "I2M+spec4", "I2M+spec4lookup12", "I2M+spec2")]),
    "minp": (1, [(f"MP_{q}", f"I2M+{q}", {}, {"agent": True, "timed": True}) for q in ("prod", "s4p5", "s6p5", "s5p3", "s5", "s4p3")]),
    "dvquick": (2, [(f"DQ_I2M_32k_{n}", "I2M", {"reserve": 256, "spec": sp, "env": {**QF, "STRATA_MMVF_ROWS": "1", "STRATA_LFUSE": "1", "STRATA_LFUSE_PAIR": "0", **e},
                     "extra": x}, {}) for n, sp, e, x in (
        ("base", 4, {}, []), ("px96", 4, {"STRATA_MTP_HEAD_PREFIX": "98304"}, []), ("px64", 4, {"STRATA_MTP_HEAD_PREFIX": "65536"}, []),
        ("dv44", 4, {}, ["--mtp-draft-vocab", str(rm.PROMPTS / "draft_vocab_qwen4.bin")]))]),
    "onewave": (2, [(f"OW_I2M_32k_{n}", "I2M", {"reserve": 256, "spec": 4, "extra": ["--mtp-draft-vocab", str(rm.PROMPTS / "draft_vocab_qwen4.bin")],
                     "env": {**QF, "STRATA_MMVF_ROWS": "1", "STRATA_LFUSE": "1", "STRATA_LFUSE_PAIR": "0", **e}}, {})
                    for n, e in (("base", {}), ("r2", {"STRATA_MMVQ_ONEWAVE": "2"}), ("r4", {"STRATA_MMVQ_ONEWAVE": "4"}))]),
    "dpp": (5, [(f"DP_I2M_32k_{n}", "I2M", {**ALL, "bin": str(BIN / b)}, {}) for n, b in (("base", "strata-0930"), ("dpp", "strata-dpp"))]),
    "mtpwin": (1, [(f"MW_I2M_{c}k_{n}", "I2M", {**ALL, "bin": str(BIN / "strata-0930"), "extra": ALL["extra"] + x}, {})
                   for c in (32, 128) for n, x in (("base", []), *((f"w{w}", ["--mtp-window", str(w)]) for w in (16384, 8192, 4096, 2048)))]),
    "mtpwin2": (2, [(f"MX_I2M_128k_{n}", "I2M", {**ALL, "bin": str(BIN / "strata-0930"), "extra": ALL["extra"] + x}, {})
                    for n, x in (("base", []), ("w8192", ["--mtp-window", "8192"]))]),
    "pad": (3, [(f"PD_I2M_32k_{n}", "I2M", {**ALL, "bin": str(BIN / "strata-pad"), "env": {**ALL["env"], **e}}, {})
                for n, e in (("base", {}), ("pad", {"STRATA_GRID_PAD": "1"}), ("padpair", {"STRATA_GRID_PAD": "1", "STRATA_LFUSE_PAIR": "1"}))]),
    "pad2": (3, [(f"P2_I2M_32k_{n}", "I2M", {**ALL, "bin": str(BIN / "strata-pad"), "max_new": 2048, "env": {**ALL["env"], **e}}, {})
                 for n, e in (("base", {}), ("pad", {"STRATA_GRID_PAD": "1"}), ("padpair", {"STRATA_GRID_PAD": "1", "STRATA_LFUSE_PAIR": "1"}))]),
    "dvocab": (1, [(f"DV_{q}", f"I2M+{q}", {}, {"agent": True, "timed": True}) for q in ("new", "stock", "dv44", "stockfit")]),
    "stock": (1, [(f"ST_{q}", f"I2M+{q}", {}, {"agent": True, "timed": True}) for q in ("gtt", "new.b", "stock", "dv44.b", "gtt.b", "stockfit")]),
    "stockfix": (2, [(f"SF_I2M_{c}k_{n}", "I2M", {"max_new": 2048, "spec": 4, "reserve": 256, **x}, {}) for c in (32,) for n, x in (
        ("live", {"bin": str(BIN / "strata-0930"), "extra": ALL["extra"], "env": {**ALL["env"], "STRATA_MMVQ_ONEWAVE": "0"}}),
        ("new", {"bin": str(BIN / "strata-pad"), "extra": ALL["extra"], "env": {**ALL["env"], "STRATA_GRID_PAD": "1", "STRATA_LFUSE_PAIR": "1"}}),
        ("stock", {"bin": str(BIN / "strata-upstream"), "bare": True, "kv": "int8", "extra": ["--spec-min-p", "0.5"], "env": {},
                   "drop": ["--vram-reserve-mib", "--pcie-frac", "--native-head-gguf"],
                   "profile": "/home/tonym/Projects/strata-avalanche/patches/qwen4-35b-neutral-profile.bin"}),
        ("stockfit", {"bin": str(BIN / "strata-upstream"), "bare": True, "env": {}}))]),
    "stockmax": (2, [(f"SF_I2M_32k_stockmax", "I2M", {**ALL, "bin": str(BIN / "strata-upstream"), "max_new": 2048, "env": {**ALL["env"], "STRATA_LFUSE_PAIR": "1"}}, {}),
                     (f"SF_I2M_32k_newb", "I2M", {**ALL, "bin": str(BIN / "strata-pad"), "max_new": 2048,
                                                  "env": {**ALL["env"], "STRATA_GRID_PAD": "1", "STRATA_LFUSE_PAIR": "1"}}, {})]),
    "now": (2, [(f"NW_I2M_32k_{n}", "I2M", {"max_new": 2048, "spec": 4, "reserve": 256, **x}, {}) for n, x in (
        ("ours", {"bin": str(BIN / "strata-pad"), "extra": ALL["extra"], "env": {**ALL["env"], "STRATA_GRID_PAD": "1", "STRATA_LFUSE_PAIR": "1"}}),
        ("v42", {"bin": V42, "bare": True, "kv": "int8", "extra": ["--spec-min-p", "0.5"], "env": {},
                 "drop": ["--vram-reserve-mib", "--pcie-frac", "--native-head-gguf"],
                 "profile": "/home/tonym/Projects/strata-avalanche/patches/qwen4-35b-neutral-profile.bin"}),
        ("v42max", {"bin": V42, "extra": ALL["extra"], "env": {**ALL["env"], "STRATA_GRID_PAD": "1", "STRATA_LFUSE_PAIR": "1"}}))]),
    "src42": (2, [(f"S42_I2M_32k_{n}", "I2M", {"max_new": 2048, "spec": 4, "reserve": 256, "drop": ["--expert-cache"], "bin": str(B42 / b),
                                               "extra": ["--expert-cache", "10240", *ALL["extra"]], "env": {**FIT42, **e}}, {}) for n, b, e in (
        ("plain", "strata-42plain", {}), ("ours", "strata-42ours", {}), ("slowhc", "strata-42ours", {"STRATA_HIP_FAST_DEC": "0"}))]),
    "sw42": (1, [(f"W42_I2M_32k_{n}", "I2M", {"max_new": 2048, "spec": 4, "reserve": 256, "drop": ["--expert-cache"], "bin": str(B42 / "strata-42ours"),
                                              "extra": ["--expert-cache", "10240", *ALL["extra"]], "env": {**FIT42, **e}}, {}) for n, e in (
        ("base", {}), ("noexpv2", {"STRATA_EXPERT_V2": "0"}), ("noexpv2k", {"STRATA_EXPERT_V2K": "0"}), ("noattnv3", {"STRATA_ATTN_V3": "0"}),
        ("nosellong", {"STRATA_SELECT_LONG": "0"}), ("nogdnsplit", {"STRATA_GDN_SPLIT": "0"}), ("lanecell", {"STRATA_ATTN_LANECELL": "1"}),
        ("oldset", {"STRATA_EXPERT_V2": "0", "STRATA_EXPERT_V2K": "0", "STRATA_ATTN_V3": "0", "STRATA_SELECT_LONG": "0", "STRATA_GDN_SPLIT": "0",
                    "STRATA_ATTN_LANECELL": "1", "STRATA_HIP_FAST_DEC": "0"}), ("base2", {}))]),
    "rd42": (1, [(f"R42_I2M_32k_{n}", "I2M", {"max_new": 2048, "spec": 4, "reserve": 256, "drop": ["--expert-cache"], "bin": str(B42 / "strata-42ours"),
                                              **k, "extra": ["--expert-cache", "10240", *ALL["extra"]], "env": {**BEST42, **e}}, {}) for n, k, e in (
        ("base", {}, {}), ("i8r24", {"kv": "int8", "kv_res": 24576}, {}), ("i8r16", {"kv": "int8", "kv_res": 16384}, {}),
        ("k8r16", {"kv_res": 16384}, {}), ("i8r24n", {"kv": "int8", "kv_res": 24576}, {"STRATA_MMVQ_ONEWAVE": "0"}), ("base2", {}, {}))]),
    "ck42": (1, [(f"C42_I2M_32k_{n}", "I2M", {"max_new": 1024, "spec": 4, "reserve": 256, "kv": "int8", "kv_res": 24576, "drop": ["--expert-cache"], "bin": str(B42 / "strata-42ours"),
                                              **k, "extra": ["--expert-cache", "10240", *ALL["extra"]], "env": {**BEST42, **e}}, {}) for n, k, e in (
        ("p32", {}, {}), ("p16", {"prefill": "16384"}, {}), ("p8", {"prefill": "8192"}, {}), ("p4", {"prefill": "4096"}, {}),
        ("p16tune", {"prefill": "16384"}, {"STRATA_HIPBLASLT_TUNING": "/home/tonym/Projects/strata/build-42/src/terminal/tools/hip/gfx1201-hipblaslt-100500.txt"}), ("p32b", {}, {}))]),
    "lib42": (1, [(f"L42_I2M_32k_{n}", "I2M", {"max_new": 1024, "spec": 4, "reserve": 256, "kv": "int8", "kv_res": 24576, "prefill": "16384", "drop": ["--expert-cache"],
                                               "bin": b, "extra": ["--expert-cache", "10240", *ALL["extra"]], "env": {**BEST42, **e}}, {}) for n, b, e in (
        ("ours", str(B42 / "strata-42ours"), {}), ("pkgbin", V42, {}), ("pkglibs", str(B42 / "strata-42ours"), {"LD_LIBRARY_PATH": str(Path(V42).parent)}),
        ("ours2", str(B42 / "strata-42ours"), {}))]),
    "lt42": (1, [(f"T42_I2M_32k_{n}", "I2M", {"max_new": 1024, "spec": 4, "reserve": 256, "kv": "int8", "kv_res": 24576, "prefill": "16384", "drop": ["--expert-cache"],
                                              "bin": str(B42 / "strata-42ours"), "extra": ["--expert-cache", "10240", *ALL["extra"]],
                                              "env": {**BEST42, "LD_LIBRARY_PATH": str(Path(V42).parents[1] / d)}}, {}) for n, d in (("lt", "lt"), ("ltblas", "ltblas"), ("lt2", "lt"))]),
    "q42": (1, [(f"QL_{q}", q, {}, {"quality": True}) for q in ("I2M+v42", "I2M+v42lt")]),
    "ag42lt": (1, [("A42_v42lt", "I2M+v42lt", {}, {"agent": True, "timed": True})]),
    "ex42n": (1, [("EX_I2M+v42n", "I2M+v42n", {}, {"exam": True})]),
    "ex42": (1, [("EX_I2M+v42lt", "I2M+v42lt", {}, {"exam": True})]),
    "dr42": (1, [(f"DR_I2M+{n}", f"I2M+{n}", {}, {"draft": True, "timed": True}) for n in ("v42n", "v42df6p35", "v42df8p35", "v42df8p20", "v42df5p35", "v42df6p50", "v42dq6p35")]),
    # the kernel without register spills against the old one: same text forced (--spec-follow), widths 1-8 in turn, a hash of every window's numbers
    "gl42": (1, [(f"GL42_I2M_32k_{n}", "I2M", {"max_new": 1024, "spec": 8, "reserve": 256, "kv": "int8", "kv_res": 24576, "prefill": "16384", "drop": ["--expert-cache"],
                  "bin": str(B42 / f"strata-42{b}"), "extra": ["--expert-cache", "10240", *ALL["extra"], "--spec-follow", str(HERE / "prompts/follow_1k.tokens"),
                                                               "--window-hashes", str(HERE / f"raw/GL42_{n}.hashes")],
                  "env": {**BEST42, "STRATA_ROUTE_GATE": "1", "STRATA_Q4_ARCH": "1", "STRATA_FUSE_CONVAB": "1", "STRATA_VERIFY_QDEDUP": "1",
                          "STRATA_SPEC_T_CYCLE": "4,5,6,7,8", **e}}, {}) for n, b, e in (
        ("old", "gate", {}), ("lean", "lean", {}), ("lean2", "lean", {"STRATA_GR_DOWN_RPW": "2"}), ("lean1", "lean", {"STRATA_GR_DOWN_RPW": "1"}))]),
    "td42": (1, [("TD42_I2M_32k_df6", "I2M", {"max_new": 512, "spec": 6, "reserve": 256, "kv": "int8", "kv_res": 24576, "prefill": "16384", "drop": ["--expert-cache"],
                  "bin": str(B42 / "strata-42lean"), "extra": ["--expert-cache", "10240", *ALL["extra"], *DF2, "--draft-conf", "0.5"],
                  "env": {**BEST42, "STRATA_ROUTE_GATE": "1", "STRATA_Q4_ARCH": "1", "STRATA_FUSE_CONVAB": "1", "STRATA_VERIFY_QDEDUP": "1"}}, {"trace": True})]),
    "dr44": (1, [(f"DR_I2M+{n}", f"I2M+{n}", {}, {"draft": True, "timed": True}) for n in ("v42df6p50.b", "v42n.b", "v42df6p35.b")]),
    "ag43": (1, [(f"A42_{q}", f"I2M+{q}", {}, {"agent": True, "timed": True}) for q in ("v42n", "v42df6p50")]),
    "ex43": (1, [("EX_I2M+v42df6p50", "I2M+v42df6p50", {}, {"exam": True})]),
    "dr43": (1, [(f"DR_I2M+{n}", f"I2M+{n}", {}, {"draft": True, "timed": True}) for n in ("v42dq8p50", "v42dq8p20", "v42dq8p65", "v42dq7p35")]),
    "dq42": (1, [(f"DR_I2M+{n}", f"I2M+{n}", {}, {"draft": True, "timed": True}) for n in ("v42dq6p35", "v42dq8p35")]),
    # what each row of the verify window costs: the engine's own timing of widths 1-8, then a kernel trace at widths 1, 4 and 8
    "wc42": (1, [(f"WC42_I2M_32k_{n}", "I2M", {"max_new": 256 if h else 1024, "spec": 8, "reserve": 256, "kv": "int8", "kv_res": 24576, "prefill": "16384", "drop": ["--expert-cache"],
                  "bin": str(B42 / "strata-42gate"), "extra": ["--expert-cache", "10240", *ALL["extra"]],
                  "env": {**BEST42, "STRATA_ROUTE_GATE": "1", "STRATA_Q4_ARCH": "1", "STRATA_FUSE_CONVAB": "1", "STRATA_VERIFY_QDEDUP": "1", "STRATA_SPEC_T_CYCLE": c}}, h)
                 for n, c, h in (("cyc", "1,2,3,4,5,6,7,8", {}), ("t1", "1", {"trace": True}), ("t4", "4", {"trace": True}), ("t8", "8", {"trace": True}))]),
    "df42": (1, [(f"DF42_I2M_32k_{n}", "I2M", {"max_new": 1024, "spec": sp, "reserve": 256, "kv": "int8", "kv_res": 24576, "prefill": "16384", "drop": ["--expert-cache"], "bin": str(B42 / "strata-42b6"),
                                              "extra": ["--expert-cache", "10240", *ALL["extra"], *DF2, "--draft-conf", c],
                                              "env": {**BEST42, "STRATA_ROUTE_GATE": "1", "STRATA_Q4_ARCH": "1", "STRATA_FUSE_CONVAB": "1"}}, {}) for n, sp, c in (
        ("s4", 4, "0.0"), ("s5c35", 5, "0.35"), ("s6c35", 6, "0.35"), ("s6c50", 6, "0.5"), ("s8c35", 8, "0.35"))]),
    "b642": (1, [(f"B642_I2M_32k_{n}", "I2M", {"max_new": 2048, "spec": 4, "reserve": 256, "kv": "int8", "kv_res": 24576, "prefill": "16384", "drop": ["--expert-cache"], "bin": str(B42 / "strata-42b6"),
                                              "extra": ["--expert-cache", "10240", *ALL["extra"]], "env": {**BEST42, "STRATA_ROUTE_GATE": "1", "STRATA_Q4_ARCH": "1", "STRATA_FUSE_CONVAB": "1", **e}}, {}) for n, e in (
        ("n", {}), ("dedup", {"STRATA_VERIFY_QDEDUP": "1"}), ("b2", {"STRATA_B6_MMVQ_ROWS": "2"}), ("b4", {"STRATA_B6_MMVQ_ROWS": "4"}),
        ("n2", {}), ("dedup2", {"STRATA_VERIFY_QDEDUP": "1"}), ("b2b", {"STRATA_B6_MMVQ_ROWS": "2"}))]),
    "st42": (1, [(f"ST42_I2M_32k_{n}", "I2M", {"max_new": 2048, "spec": 4, "reserve": 256, "kv": "int8", "kv_res": 24576, "prefill": "16384", "drop": ["--expert-cache"], "bin": str(B42 / "strata-42gate"),
                                              "extra": ["--expert-cache", "10240", *ALL["extra"]], "env": {**BEST42, "STRATA_ROUTE_GATE": "1", **e}}, {}) for n, e in (
        ("gate", {}), ("shstream", {"STRATA_SH_STREAM": "1"}), ("convab", {"STRATA_FUSE_CONVAB": "1"}), ("onecommit", {"STRATA_ONE_TOKEN_COMMIT": "1"}),
        ("gate2", {}), ("shstream2", {"STRATA_SH_STREAM": "1"}), ("convab2", {"STRATA_FUSE_CONVAB": "1"}))]),
    "arch42": (1, [(f"AR42_I2M_32k_{n}", "I2M", {"max_new": 2048, "spec": 4, "reserve": 256, "kv": "int8", "kv_res": 24576, "prefill": "16384", "drop": ["--expert-cache"], "bin": str(B42 / "strata-42gate"),
                                                "extra": ["--expert-cache", "10240", *ALL["extra"]], "env": {**BEST42, "STRATA_ROUTE_GATE": "1", **e}}, {}) for n, e in (
        ("gate", {}), ("archgate", {"STRATA_Q4_ARCH": "1"}), ("arch", {"STRATA_Q4_ARCH": "1", "STRATA_ROUTE_GATE": "0"}),
        ("archgate2", {"STRATA_Q4_ARCH": "1"}), ("arch2", {"STRATA_Q4_ARCH": "1", "STRATA_ROUTE_GATE": "0"}), ("gate2", {}))]),
    "up44": (4, [(f"U44_I2M_32k_{n}_{i}", "I2M", {"max_new": 2048, "spec": 4, "reserve": 256, "kv": "int8", "kv_res": 24576, "prefill": "16384", "drop": ["--expert-cache"],   # ABBA a change
                  "bin": str(B44 / f"strata-44-{b}"), "extra": ["--expert-cache", "10240", *ALL["extra"]], "env": {**BEST42, "STRATA_MMVQ_ONEWAVE": "0", **e}}, {})
                 for n, x in UP44.items() for i, b, e in (("A1", "v0.2.44", {}), ("B1", n, x), ("B2", n, x), ("A2", "v0.2.44", {}))]),
    "gate42": (1, [(f"RG42_I2M_32k_{n}", "I2M", {"max_new": 2048, "spec": 4, "reserve": 256, "kv": "int8", "kv_res": 24576, "prefill": "16384", "drop": ["--expert-cache"], "bin": str(B42 / "strata-42gate"),
                                                "extra": ["--expert-cache", "10240", *ALL["extra"]], "env": {**BEST42, **e}}, {}) for n, e in (
        ("base", {}), ("gate", {"STRATA_ROUTE_GATE": "1"}), ("arch", {"STRATA_Q4_ARCH": "1"}), ("gate2", {"STRATA_ROUTE_GATE": "1"}), ("base2", {}))]),
    "gr42": (1, [(f"G42_I2M_32k_{n}", "I2M", {"max_new": 1024, "spec": 4, "reserve": 256, "kv": "int8", "kv_res": 24576, "prefill": "16384", "drop": ["--expert-cache"], "bin": str(B42 / "strata-42ours"),
                                              "extra": ["--expert-cache", "10240", *ALL["extra"]], "env": {**BEST42, **e}}, {}) for n, e in (
        ("base", {}), ("rpw2", {"STRATA_GR_DOWN_RPW": "2"}), ("rpw1", {"STRATA_GR_DOWN_RPW": "1"}), ("g1", {"STRATA_GR_Q32_G": "1"}), ("g4", {"STRATA_GR_Q32_G": "4"}),
        ("g8", {"STRATA_GR_Q32_G": "8"}), ("rdna", {"STRATA_GR_RDNA": "1"}), ("rpw2g4", {"STRATA_GR_DOWN_RPW": "2", "STRATA_GR_Q32_G": "4"}), ("arch", {"STRATA_Q4_ARCH": "1"}), ("archx", {"STRATA_Q4_ARCH": "1", "STRATA_Q4_ARCH_EXACT": "1"}), ("base2", {}))]),
    "tr42": (1, [("TR42_I2M_32k", "I2M", {"max_new": 512, "spec": 4, "reserve": 256, "kv": "int8", "kv_res": 24576, "prefill": "16384", "drop": ["--expert-cache"],
                                         "bin": str(B42 / "strata-42ours"), "extra": ["--expert-cache", "10240", *ALL["extra"]], "env": BEST42}, {"trace": True})]),
    "ag42": (1, [(f"A42_{q}", f"I2M+{q}", {}, {"agent": True, "timed": True}) for q in ("v42", "v42.b")]),
    "nowfit": (2, [(f"NF_I2M_32k_{n}", "I2M", {"max_new": 2048, "spec": 4, "reserve": 256, **x}, {}) for n, x in (
        ("fit", {"bin": V42, "drop": ["--expert-cache"], "extra": ["--expert-cache", "10240", *ALL["extra"]],
                 "env": {**ALL["env"], "STRATA_GRID_PAD": "1", "STRATA_LFUSE_PAIR": "1",
                         "STRATA_Q8_PACKED": "0", "STRATA_Q6_PACKED": "0", "STRATA_Q45_PACKED": "0"}}),
        ("ours", {"bin": str(BIN / "strata-pad"), "extra": ALL["extra"], "env": {**ALL["env"], "STRATA_GRID_PAD": "1", "STRATA_LFUSE_PAIR": "1"}}))]),
    "spec5": (1, [(f"S5_{q}", f"I2M+{q}", {}, {"agent": True, "timed": True}) for q in ("new5", "new.c", "new5.b")]),
    "examref": (1, [(f"EX_{q}", q, {}, {"exam": True}) for q in ("Q4+q8llama", "I2M+llama")]),
    "exam": (1, [(f"EX_{q}", q, {}, {"exam": True}) for q in ("I2M+prod", "Q3+mmvf", "Q4")]),
    "recall": (1, [(f"RC_{q}", q, {}, {"recall": True}) for q in ("I2M", "Q3")]),
    "scan": (1, [(f"QL_{q}", q, {}, {"quality": True}) for q in ("I2M", "X0", "X8", "X16", "X24", "X32")]),
    "host": (3, [(f"H_{q}_128k_{n}", q, {"reserve": 256} if q == "I2M" else {}, h) for q in ("Q3", "I2M")
                 for n, h in (("powersave", {"power": "power-saver"}), ("busy6", {"burn": 6}))]),
    "fit": (3, [("F2_I2M_128k_base", "I2M", {}, {}), ("F2_I2M_128k_res256", "I2M", {"reserve": 256}, {})]),
    "final": (3, [(f"Z_I2M_128k_{n}", "I2M", {"reserve": 256, **kw}, {})
                  for n, kw in (("spec4", {"spec": 4}), ("lookup12", {"extra": ["--lookup-max-t", "12"]}),
                                ("spec4lookup12", {"spec": 4, "extra": ["--lookup-max-t", "12"]}), ("kvq4", {"kv": "q4_0"}))]),
    "trace": (1, [("TR_I2M_32k_plain", "I2M", {"reserve": 256}, {}), ("TR_I2M_32k", "I2M", {"reserve": 256}, {"trace": True})]),
    "launch": (2, [(f"Y_I2M_32k_{n}", "I2M", {"reserve": 256, "spec": 4, "env": {**QF, **e}}, {}) for n, e in (
        ("base", {}), ("lfuse", {"STRATA_LFUSE": "1"}), ("onetok", {"STRATA_ONE_TOKEN_COMMIT": "1"}),
        ("q8packed", {"STRATA_Q8_PACKED": "1"}), ("q6packed", {"STRATA_Q6_PACKED": "1"}), ("mmvfrows", {"STRATA_MMVF_ROWS": "1"}),
        ("expv2", {"STRATA_EXPERT_V2": "1"}), ("gdnsplit", {"STRATA_GDN_SPLIT": "1"}), ("plebatch", {"STRATA_PLE_BATCH": "1"}),
        ("sidemix", {"STRATA_SIDE_MIXER": "1"}), ("convab", {"STRATA_FUSE_CONVAB": "1"}), ("noqfuse", {"STRATA_QFUSE": "0"}))]),
    "combo": (4, [(f"W_I2M_32k_{n}", "I2M", {"reserve": 256, "spec": 4, "env": {**QF, **{f"STRATA_{k}": "1" for k in e.split()}}}, {})
                  for n, e in (("base", ""), ("mmvf", "MMVF_ROWS"), ("mmvf_convab", "MMVF_ROWS FUSE_CONVAB"),
                               ("mmvf_lfuse_onetok", "MMVF_ROWS LFUSE ONE_TOKEN_COMMIT"),
                               ("all5", "MMVF_ROWS FUSE_CONVAB LFUSE ONE_TOKEN_COMMIT EXPERT_V2"))]),
    "trace2": (1, [(f"TR_I2M_32k_{n}", "I2M", {"reserve": 256, "spec": 4, "env": {**QF, **e}}, {"trace": True})
                   for n, e in (("s4base", {}), ("s4lfuse", {"STRATA_LFUSE": "1"}), ("s4mmvf", {"STRATA_MMVF_ROWS": "1"}))]),
    # needs STRATA_BIN=build-exp/build/strata (patches/avalanche-lfuse-256-experts-kquant-pair.patch)
    "merge": (3, [(f"M_I2M_32k_{n}", "I2M", {"reserve": 256, "spec": 4, "env": {**QF, "STRATA_MMVF_ROWS": "1", **e}}, {})
                  for n, e in (("base", {}), ("lfuse", {"STRATA_LFUSE": "1"}),
                               ("gate", {"STRATA_LFUSE": "1", "STRATA_LFUSE_PAIR": "0"}),
                               ("pair", {"STRATA_LFUSE": "1", "STRATA_LFUSE_GATE": "0"}))]),
    "mtrace": (1, [(f"TR_I2M_32k_m{n}", "I2M", {"reserve": 256, "spec": 4, "env": {**QF, "STRATA_MMVF_ROWS": "1", **e}}, {"trace": True})
                 for n, e in (("base", {}), ("lfuse", {"STRATA_LFUSE": "1"}))]),
    "layout": (2, [(f"R_I2M_32k_{n}", "I2M", {"reserve": 256, "spec": 4, "env": {**QF, "STRATA_MMVF_ROWS": "1", "STRATA_LFUSE": "1",
                    "STRATA_LFUSE_PAIR": "0", **{f"STRATA_{k}": v for k, v in e.items()}}}, {})
                   for n, e in (("base", {}), ("qdedup", {"VERIFY_QDEDUP": "1"}), ("rows2", {"B6_MMVQ_ROWS": "2"}), ("rows4", {"B6_MMVQ_ROWS": "4"}),
                                ("rows8", {"B6_MMVQ_ROWS": "8"}), ("rdna", {"RDNA_Q6K": "1"}), ("rdnaall", {"RDNA_Q6K": "1", "RDNA_KQ_ALL": "1"}),
                                ("rdnagr", {"GR_RDNA": "1"}))]),
    "long": (1, [(f"LE_{q}", q, {}, {"long": True, "timed": True}) for q in ("Q3+mmvf", "I2M+prod", "I2M+prod3")]),
    "tune": (3, [(f"T_I2S_32k_{pn}_{n}", "I2S", {**p, **kw}, {})
                 for pn, p in (("code", {}), ("edit", {"prompt": "edit_32k.tokens"}))
                 for n, kw in (("base", {}), ("spec2", {"spec": 2}), ("spec4", {"spec": 4}),
                               ("lookup12", {"extra": ["--lookup-max-t", "12"]}),
                               ("spec4lookup12", {"spec": 4, "extra": ["--lookup-max-t", "12"]}))]),
    "kv": (3, [(f"V_I2S_128k_{n}", "I2S", kw, {})
               for n, kw in (("base", {}), ("kvq4", {"kv": "q4_0"}), ("kvint8", {"kv": "int8"}), ("kvres64k", {"kv_res": 65536}))]),
    "knobs": (4, [("N_Q3_128k_base", "Q3", {}, {}),
                  ("N_Q3_128k_lookup12", "Q3", {"extra": ["--lookup-max-t", "12"]}, {}),
                  ("N_Q3_128k_spec4", "Q3", {"spec": 4}, {}),
                  ("N_Q3_128k_kvq4", "Q3", {"kv": "q4_0"}, {})]),
    "edit": (4, [("E_Q3_32k_edit_base", "Q3", {"prompt": "edit_32k.tokens"}, {}),
                 ("E_Q3_32k_edit_lookup12", "Q3", {"prompt": "edit_32k.tokens", "extra": ["--lookup-max-t", "12"]}, {})]),
}


def _win_alive(pid: int) -> bool:
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return b"run_clean" in f.read()
    except OSError:
        return False


rf._win_alive = _win_alive


def wlog(msg: str) -> None:
    rm.log(f"clean: {msg}")


def get_power() -> str:
    return subprocess.run(["powerprofilesctl", "get"], capture_output=True, text=True).stdout.strip()


def set_power(profile: str) -> None:
    if get_power() != profile:
        subprocess.run(["powerprofilesctl", "set", profile], check=True)
        time.sleep(2)


def build_todo(stage: str) -> list[tuple]:
    done = {json.loads(l)["label"] for l in rm.RESULTS.read_text().splitlines() if l.strip()}
    reps, configs = STAGES[stage]
    todo = []
    for rep in range(1, reps + 1):
        for name, q, kw, host in (configs if rep % 2 else configs[::-1]):
            if host.get("quality") and (HERE / f"quality/{q}.tsv.seg.json").exists():
                continue
            if host.get("exam") and ((HERE / f"exam_eval/{q}.math.jsonl").exists() or "llama" in q and (HERE / f"exam_eval/{q}.mmlu.jsonl").exists()):
                continue
            if any((HERE / f"{QUALITY[k]}/{q}.jsonl").exists() for k in host.keys() & QUALITY):
                continue
            if f"{name}_r{rep}" not in done:
                todo.append((f"{name}_r{rep}", q, rm.variant(q.partition("+")[0], **{"env": QF, **kw}), host))
    return todo


def chat_idle() -> bool:
    """No request activity in the live container's log for CHAT_IDLE."""
    r = subprocess.run(["docker", "logs", "--since", CHAT_IDLE, "strata-avalanche-strata-1"],
                       capture_output=True, text=True)
    return r.returncode == 0 and not RE_CHAT.search(r.stdout + r.stderr)


def wait_free(need_cpu: bool = True) -> bool:
    """Nobody chatting and, for stages that measure speed, an idle CPU at the same time."""
    t0 = time.time()
    while time.time() - t0 < IDLE_WAIT_S and not ABORT.exists():
        if (not need_cpu or host_state.wait_cpu_idle(IDLE_WAIT_S, lambda m: None)) and chat_idle():
            return True
        time.sleep(30)
    return False


def problems() -> list[str]:
    out = []
    if ABORT.exists():
        out.append(f"abort marker present: {ABORT}")
    quiet = time.time() - rm.avalanche_last_change()
    if quiet < rm.QUIET_S:
        out.append(f"avalanche tree changed {quiet / 60:.0f} min ago; the binary may be mid-build")
    if not Path(rm.STRATA_BIN).exists():
        out.append(f"engine binary missing: {rm.STRATA_BIN}")
    return out


def run_one(label: str, q: str, cfg: dict, host: dict) -> dict:
    set_power(host.get("power", "performance"))
    if host.keys() & QUALITY:
        rm.wait_until_quiet(first=False)
        if host.get("timed"):
            host_state.wait_cpu_idle(rm.CPU_WAIT_S, wlog)
        tool = QUALITY[next(iter(host.keys() & QUALITY))]
        subprocess.run([sys.executable, str(HERE / f"{tool}.py"), "run", q], check=False)  # separate, so Ctrl-C ends it too
        return {"cpu_slowed": None}
    if host.get("trace"):
        host_state.wait_cpu_idle(rm.CPU_WAIT_S, wlog)
        cmd, env = rm.build_cmd(q, 32, cfg)
        out = HERE / "trace" / label
        with open(rm.RAW / f"{label}.txt", "w") as f:
            subprocess.run(["rocprofv3", "--kernel-trace", "--memory-copy-trace", "--output-format", "csv", "-d", str(out), "--", *cmd],
                           env=env if isinstance(env, dict) and "PATH" in env else {**os.environ, **rm.COMMON_ENV, **cfg["env"]},
                           stdout=f, stderr=subprocess.STDOUT, timeout=900, check=False)
        return {"cpu_slowed": None}
    burners = []
    try:
        if host.get("burn"):
            host_state.wait_cpu_idle(rm.CPU_WAIT_S, wlog)
            burners = [subprocess.Popen([sys.executable, "-c", "while True: pass"]) for _ in range(host["burn"])]
        return rm.run_case(label, q, 32 if "_32k_" in label else 128, cfg, idle_wait=not burners)
    finally:
        for b in burners:
            b.kill()
            b.wait()


def other_stage() -> bool:
    """Another run_clean.py stage (not a watchdog, not this process) is running."""
    for p in Path("/proc").glob("[0-9]*/cmdline"):
        try:
            a = p.read_bytes().split(b"\0")
        except OSError:
            continue
        if any(x.endswith(b"run_clean.py") for x in a[1:4]) and b"python" in a[0] and b"--watchdog" not in a and b"--check" not in a \
                and int(p.parent.name) != os.getpid():
            return True
    return False


def main() -> None:
    args = sys.argv[1:]
    if len(args) == 3 and args[0] == "--watchdog":
        while _win_alive(int(args[1])):
            time.sleep(2)
        # a later stage has its own watchdog: rescuing here would kill its engine (happened 2026-12-25 03:45)
        if other_stage():
            return
        rf.watchdog(int(args[1]), Path(args[2]))
        return
    if not args or args[0] not in STAGES:
        sys.exit(__doc__)
    stage = args[0]
    todo, bad = build_todo(stage), problems()
    if "--check" in args:
        for label, q, cfg, host in todo:
            print(f"  {label:26s} {q} spec={cfg['spec']} kv={cfg['kv']} extra={cfg.get('extra')} host={host} env={cfg['env']}")
        print(f"{len(todo)} runs to go; power={get_power()}; host now: {host_state.measure()}")
        print("problems:", bad or "none")
        return
    if bad or not todo:
        sys.exit("not starting: " + ("; ".join(bad) or "nothing to run"))
    signal.signal(signal.SIGTERM, rf._term)
    need_cpu = not all(h.keys() & QUALITY and not h.get("timed") for _, _, _, h in todo)
    wlog(f"stage {stage}: waiting for {'an idle CPU and ' if need_cpu else ''}{CHAT_IDLE} without chat")
    if not wait_free(need_cpu):
        sys.exit("machine never went idle (or abort marker); container untouched")
    power_before = get_power()
    subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--watchdog", str(os.getpid()), str(rm.COMPOSE_DIR)],
                     start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    wlog(f"stage {stage}: {len(todo)} runs; stopping the live strata container")
    try:
        subprocess.run(["docker", "compose", "stop", "strata"], cwd=rm.COMPOSE_DIR, check=True)
        rm.wait_until_quiet(first=False)
        retries = 0
        while todo:
            if ABORT.exists():
                wlog("abort marker seen; stopping here")
                break
            label, q, cfg, host = todo.pop(0)
            row = run_one(label, q, cfg, host)
            if row["cpu_slowed"] and not host and "_x" not in label and retries < MAX_RETRIES:
                retries += 1
                todo.append((f"{label}_x1", q, cfg, host))
    except KeyboardInterrupt:
        wlog("interrupted")
    finally:
        wlog("starting the live strata container again")
        subprocess.run(["docker", "compose", "start", "strata"], cwd=rm.COMPOSE_DIR, check=False)
        set_power(power_before)
        wlog(f"window complete; power profile back to {power_before}")


if __name__ == "__main__":
    main()
