# strata — Qwen4-35B-A3B on an RX 9070 XT

Ops + research workspace for running **Qwen4-35B-A3B** (57B total parameters including a 20B n-gram
embedding table; ~3B active per token) locally on an **RX 9070 XT 16 GB (gfx1201)** + i5-10600K +
64 GB DDR4 + PCIe 3.0. The engine is **Strata** (Niko1221/Strata) with the **jordan01236/strata-qwen4**
patches, built from pinned commits inside a hardened Docker sandbox. This stack also serves Claude Code
sessions locally when a subscription limit is hit — see `docker/strata-qwen4/CLAUDE_CODE.md`.

## Layout

| Path | What it is |
| --- | --- |
| `docker/avalanche/` | **The live stack since 2026-12-26** (copy of the deployment repo): Strata v0.2.42 + our gfx1201 kernels. |
| `docker/strata-qwen4/` | The earlier stack, whose `data/` folder is still in use: `Dockerfile` (pinned Strata + fork commits, ROCm 7.13 wheel), `compose.yml` (isolated network, socat proxy published on 127.0.0.1 only), `entrypoint.sh` (model pack / MTP prep), `make_config.py`, `.env.example`, `claude-strata` + `CLAUDE_CODE.md` (the Claude Code workflow). `data/` (gitignored) holds packs, MTP layers, the learned expert profile, conversation spill and engine logs. |
| `reports/` | Research conclusions — start with `Qwen 35B A3B on RX 9070 XT.md`. |
| `research_notes/` | The sourced research behind the report (quants, inference engines, MoE offload, custom kernels vs tuning). |
| `benchmarks/` | Benchmark matrices; see `long-context-2026-12-22/run_matrix.py`. |
| `install.sh` | Reference copy of the upstream Strata Terminal one-line installer. |

## Get the model

Everything here runs on public downloads. The live stack serves the **2-bit UD-IQ2_M** build (the one the
284 tok/s numbers come from): two GGUF shards from
[unsloth/Qwen4-35B-A3B-GGUF → UD-IQ2_M](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/main/UD-IQ2_M)
(~27 GB; Unsloth builds embed the MTP head — ggml-org files need a separate MTP sidecar):

- `Qwen4-35B-A3B-UD-IQ2_M-00001-of-00002.gguf`
- `Qwen4-35B-A3B-UD-IQ2_M-00002-of-00002.gguf`

Put both under `$MODELS_DIR/UD-IQ2_M/` (default `/mnt/storage/models`), then set in `.env`:

```sh
MODEL_GGUF=UD-IQ2_M/Qwen4-35B-A3B-UD-IQ2_M-00001-of-00002.gguf
```

Prefer 3-bit quality over speed? Use `UD-Q3_K_XL` the same way — it needs a bigger RAM/VRAM split
(expert offload); see `reports/Qwen 35B A3B on RX 9070 XT.md`.

## Reproduce the video in 4 steps

1. **Download** both UD-IQ2_M shards above into `$MODELS_DIR/UD-IQ2_M/`.
2. **Configure:** `cd docker/avalanche && cp .env.example .env` — everything is pre-filled for the 2-bit
   build; set `API_KEY` (`openssl rand -hex 24`) and check `VIDEO_GID`/`RENDER_GID`/`MODELS_DIR` for your machine.
3. **Build & serve:** `docker compose build && docker compose up -d`, then
   `curl -s http://127.0.0.1:8090/health` (first start packs the model; the health check allows 30 min).
4. **Benchmark:** `cd ../../benchmarks/strata-bench && python3 run_suite.py --quick --only 2bit-live --yes`
   for a ~15-minute sanity check, or `python3 camera_run.py --both` for the ~3-minute on-camera
   2-bit vs 3-bit comparison from the video.

## Running the stack

Prereqs: models under `/mnt/storage/models` (override with `MODELS_DIR`), Docker, and your user in the
`video`/`render` groups (GIDs go in `.env`).

```sh
cd docker/strata-qwen4
cp .env.example .env          # set API_KEY (openssl rand -hex 24) and MODEL_GGUF
docker compose build          # ~10 GB of ROCm wheels, then a few minutes of compiling
docker compose up -d
curl -s http://127.0.0.1:8090/health
```

Only one stack may hold the GPU's VRAM at a time — stop `sovereign-forge-llama` first if it runs
(compose.yml says the same). The first start packs the model before serving; the health check allows
30 minutes for that.

## Tuning

Knobs live in `.env` (see `.env.example` for the full list); benchmark presets are the
`configs/avalanche-q{3,4}-champ.env` presets baked into `benchmarks/*/run_matrix.py`. The rationale
for every knob — quant choice, expert offload, MTP depth, expert cache vs PCIe 3.0 — is in
`reports/Qwen 35B A3B on RX 9070 XT.md`, including the tuning order.

## Benchmarks

```sh
python3 benchmarks/long-context-2026-12-22/run_matrix.py AB    # or: run_matrix.py extra_cases.json
```

The matrix waits for a quiet GPU, stops the live container, runs every case (results land in
`results.jsonl` + `raw/<label>.txt` next to the script) and restarts the container afterwards. If the
script is killed — even with SIGKILL — a detached watchdog restarts the container when the script's
process disappears. Paths are overridable via environment variables (defaults are this machine's):
`STRATA_BIN`, `AVALANCHE_DIR`, `STRATA_COMPOSE_DIR`, `STRATA_DATA_DIR`, `STRATA_MODELS_DIR`.

### Benchmark suite for every build (`benchmarks/strata-bench/`)

One suite that runs every setup on the same tests: 3-bit and 2-bit, stock Strata and tuned, builds `b`, `n`, `d`, `r`
and the live `v0.2.42f`. It measures generation and prompt speed, time to first token, VRAM, board power, HumanEval,
GSM8K and wikitext-2 perplexity, saves each result as it finishes (rerun the same command to carry on after a crash),
records every request in dashd through `dashd proxy`, and switches the live engine back on at the end.

```sh
cd benchmarks/strata-bench
python3 run_suite.py --dry-run                         # what will run, what is missing on this PC
python3 run_suite.py --quick --only 2bit-live --yes    # ~15-minute check that every part works
nohup python3 run_suite.py --yes > suite.out 2>&1 &    # the full run, 3-5 hours, unattended
python3 camera_run.py --both                           # ~3-minute on-camera run: 2-bit, then 3-bit
```

Tables land in `benchmarks/strata-bench/results/strata-avalanche-ladder/` (`ladder.md`, `summary.md`, CSV, JSON).
Details, and what has not been tested on this PC yet: `benchmarks/strata-bench/README.md`.

## Secrets and git

- `.env` files are gitignored at every level; `docker/strata-qwen4/data/` is ignored too, because the
  live `data/run/config.json` embeds the API key in plaintext. Never force-add them.
- `*.gpu` (GPU core dumps, gigabytes each) and `.rocprofv3/` are ignored as well.
