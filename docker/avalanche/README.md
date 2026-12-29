# Avalanche: the live container (copy)

Everything needed to rebuild the engine that serves `127.0.0.1:8090`. A copy of commit 21ef3fe in `~/Projects/strata-avalanche`, which has no
remote of its own; change it there and copy it here. `.env` (API key) and the data folder are not in git.

`cp .env.example .env`, set `API_KEY`, `MODELS_DIR`, `STRATA_DATA_DIR` and the group ids, then `docker compose build && docker compose up -d`.
The draft word list goes to `DATA/draft/draft_vocab_qwen4.bin` (copy: `benchmarks/long-context-2026-12-22/prompts/`). Model: UD-IQ2_M.
The DFlash2 drafter goes to `DATA/draft/qwen4-35b-a3b-dflash2.q4_0.pack`: `python3 -I dflash2_pack.py model.safetensors config.json out.pack --q4_0`
(Strata `terminal/tools/`), from the files of RadixArk/Qwen4-35B-A3B-Dflash2 on Hugging Face.
