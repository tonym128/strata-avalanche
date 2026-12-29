# Strata benchmark suite

Benchmarks for Qwen4-35B-A3B on the RX 9070 XT 16 GB with the Strata engine: every step from the 3-bit start to the
live 2-bit build, on the same fixed prompts and tests, with standard numbers people trust.

| File | What it does |
|---|---|
| `run_suite.py` | **The unattended run.** Every setup in `suite.json`, speed twice (forward then reverse order), quality tests, perplexity, then the tables. Resumable. |
| `camera_run.py` | **The on-camera run.** One streamed answer with a live tok/s counter and a summary box, about a minute. |
| `strata_bench.py` | The measuring code both use; also runs ad hoc (`strata_bench.py run --help`) and `selftest`. |
| `suite.json` | The fifteen setups (rungs). Edit it to add or drop one. |
| `build_stock_image.sh` | Builds `strata-avalanche:stock`: our image with the engine recompiled from the same Strata v0.2.42 commit without our kernel patch (~200 MB, about 10 minutes). |
| `build_version_images.sh` | Builds another Strata release as two images, stock and with our patch: `./build_version_images.sh v0.2.44`. Run it once before the v0.2.44 setups. |
| `contest.py`, `contest_judge.py` | The contest stage and the judge that runs inside Docker. `python3 contest.py setup` downloads the problems (0.5 GB) and builds the judge image; the first run does it by itself. |

## What it measures

| Test | How | Through |
|---|---|---|
| Generation tok/s | the repo's 4 standard prompts (`live_eval.py`), greedy, 512 tokens, 3 reps, both passes | live Strata server; engine log figure and client-side figure |
| Prompt processing tok/s, TTFT | fresh text of ~512, ~4k and ~32k tokens (wikitext-2), unique first line so no cache helps | live server |
| VRAM, board power, tok/s per W | amdgpu sysfs, sampled 5 times a second | `/sys/class/drm/card*/device` |
| HumanEval | all 164 problems, greedy pass@1, answers run in Docker with no network | live server |
| GSM8K | 250 of the 1,319 test problems (fixed seed), exact number match | live server |
| Perplexity | wikitext-2 test set, ctx 512, `llama-perplexity` from llama.cpp's Vulkan image | the GGUF file (server stopped meanwhile) |
| KL divergence (optional) | against a reference such as Q8_0: `strata_bench.py run --stages kld --kld-ref FILE` | llama.cpp |
| Contest 2026 | 47 ICPC-style problems from Sep-Nov 2026 ([fresh-contest-problems-2026](https://huggingface.co/datasets/xiaoyuanwang/fresh-contest-problems-2026), published 24 Dec), one C++ answer each, thinking on, no reply limit (the normal 131,072-token context), the model's recommended sampling, official tests and limits. Hours per setup: `--stages contest --only NAME` | live server |
| Sample answers | 3 coding and 3 reasoning prompts, saved side by side in `samples.md` | live server |

HumanEval and GSM8K are compared question by question between the 2-bit and 3-bit models, with a 95% interval,
so the table says whether a difference is more than chance (the same method as `exam_eval.py`).

## Before the long run

1. Nothing else on the GPU (one job on the card at a time) and the PC idle (time only on an idle PC).
2. Nothing to do for the power profile: the run switches to `performance` and puts the old one back (`--keep-power-profile` leaves it).
3. dashd: have `dashd serve-and-scan` running if you want the dashboard live. The suite starts `dashd proxy` on
   `127.0.0.1:8754` itself (if `dashd` is on PATH) and sends every request through it, tagged project `strata-bench`,
   one session per setup. `--no-dashd` turns that off.
4. `python3 run_suite.py --dry-run` lists every setup with `ok` or the reason it will be skipped.

## The long run

```sh
cd benchmarks/strata-bench
nohup systemd-inhibit --what=sleep:idle --why=strata-bench python3 run_suite.py --yes > suite.out 2>&1 &
tail -f results/strata-avalanche-ladder/suite.log
```

- **Time:** about 2.5 hours for all setups (the first eleven took 1 h 35 min on 28 Dec, the four v0.2.44 ones 40 min), plus about 10 minutes the first time to build the stock image
  (skip with `--no-build`). `--quick` cuts it to about an hour (2 reps, 40 HumanEval, 60 GSM8K, 60 ppl chunks).
- **Resumable:** every finished piece is saved at once in `results/strata-avalanche-ladder/results.json`. After a crash,
  a reboot or Ctrl-C, run the same command again: finished pieces are skipped. `--fresh` starts a new folder instead.
- **Skips:** a setup whose image or `.env` is missing, or that will not start, is skipped with its reason in the table;
  the rest carry on. A failed test is tried once more at the end of the run, then on the next run.
- **At the end** the engine that was live at the start is switched back on and temporary `.env.bench-*` files and tags are removed.

Results folder: `ladder.md` (the table for the video), `ladder.csv`, `summary.md` + `results.csv` (2-bit vs 3-bit head
to head), `samples.md`, `humaneval.*.jsonl` and `gsm8k.*.jsonl` (every answer), `ppl.*.log`, `suite.log`, `results.json`.
`python3 run_suite.py --report` rebuilds the tables from what is saved.

Final tables of the 28 Dec 2026 run: `published/2026-12-28/`.

## The setups (`suite.json`)

| # | Setup | How it runs | Logged before |
|---:|---|---|---|
| 1 | 3-bit, stock Strata, basic settings | stock image + `.env.v0.2.42q3s` with the compose defaults | ~119 tok/s, 23 Dec |
| 2 | 3-bit, stock Strata, our settings | stock image + `.env.v0.2.42q3s` | 127.7, 23 Dec |
| 3 | 3-bit, our engine | `v0.2.42q3s` (the 3-bit build that does not crash) | 143, 26 Dec |
| 4 | 2-bit, stock Strata, basic settings | stock image + `.env.v0.2.42f` with the compose defaults | 136.1, 25 Dec |
| 5 | 2-bit, stock Strata, our settings | stock image + `.env.v0.2.42f` | 186.0, 25 Dec |
| 6-9 | 2-bit, our builds b, n, d, r | `v0.2.42b`, `n`, `d`, `r` | 224, 240, 259, 284 |
| 10 | 2-bit, previous live engine | `v0.2.42f` | ~285, 26 Dec |
| 11 | 2-bit, live engine | `v0.2.42g` | 302 on `drafter_eval`, 27 Dec |
| 12, 13 | 3-bit and 2-bit, Strata v0.2.44, default settings | `stock-v0.2.44` image, compose defaults | - |
| 14 | 2-bit, Strata v0.2.44, our settings | `stock-v0.2.44` + `.env.v0.2.42g` | - |
| 15 | 2-bit, Strata v0.2.44, our settings and patch | `ours-v0.2.44` + `.env.v0.2.42g` | - |

Stock setups write `.env.bench-NAME` (copy of the base engine's `.env`, mode 600) and tag the stock image as
`strata-avalanche:bench-NAME`, then call `scripts/switch_engine.sh bench-NAME`, the same way every other engine is
selected. "Logged before" figures were measured on other prompts on other days, so only the fresh run is one table.

## The on-camera run

```sh
python3 camera_run.py                 # the live engine, ~1 minute
python3 camera_run.py --both          # 2-bit, then 3-bit, same prompt, side-by-side box (~3 minutes with loading)
```

The text streams in the terminal, the window title shows live tok/s, and a box at the end gives the numbers. If dashd's
proxy is running it is used, so the camera run shows up in dashd as its own session.

## What has been tested

On the real PC, 28 Dec 2026, with small sizes: every stage on the live engine (speed, HumanEval in the Docker sandbox, GSM8K,
samples, perplexity, dashd, restoring the engine and power profile); the speed stage on the four stock setups and
`v0.2.42q3s`; the sandbox against all 164 HumanEval reference solutions (164 pass); perplexity on both model files.
Perplexity needs a llama.cpp that knows Qwen4, so the image is pinned to `full-vulkan-b12973`.
The contest judge accepted all 21 BAPC jury solutions tried and rejected 26 of 27 known-bad ones (the last, a "too slow" one, fits the limit
on this CPU).
