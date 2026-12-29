# Strata Avalanche: from 3-bit to tuned 2-bit on an RX 9070 XT 16 GB

Run started 2026-12-28 19:06:16 AEDT on AMD Radeon RX 9070 XT; 637.0 minutes so far. Power profile: performance.

| # | Setup | Strata version | Our kernel patch | Generation tok/s (engine) | Generation tok/s (client) | vs first | Prompt tok/s @32k | TTFT short (ms) | VRAM peak (GiB) | Power (W) | HumanEval | GSM8K | Contest 2026 | Contest time (min) | Wikitext-2 PPL | Logged before |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 3-bit, stock Strata, basic settings | v0.2.42 (64056e7d) | none | 141 | 143 | 1.00x | 5,162 | 183 | 15.8 | 241 | - | - | - | - | - | about 119 tok/s at 128k, 23 Dec (older Strata) |
| 2 | 3-bit, stock Strata, our settings | v0.2.42 (64056e7d) | none | 143 | 142 | 1.01x | 2,610 | 187 | 15.8 | 241 | - | - | - | - | - | 127.7 tok/s with the first switches, 23 Dec |
| 3 | 3-bit, our engine (v0.2.42q3s, safe switches) | v0.2.42 (64056e7d) | build n | 145 | 146 | 1.03x | 2,851 | 192 | 15.8 | 238 | 153/164 | 244/250 | 27/47 | 307 | 7.190 | 143 tok/s, 26 Dec |
| 4 | 2-bit, stock Strata, basic settings | v0.2.42 (64056e7d) | none | 178 | 182 | 1.26x | 4,688 | 169 | 15.8 | 262 | 151/164 | 244/250 | - | - | - | 136.1 tok/s, 25 Dec (older Strata, 32k text) |
| 5 | 2-bit, stock Strata, our settings | v0.2.42 (64056e7d) | none | 242 | 252 | 1.71x | 4,640 | 116 | 15.9 | 301 | - | - | - | - | - | 186.0 tok/s, 25 Dec (older Strata) |
| 6 | 2-bit, our kernels, first v0.2.42 build | v0.2.42 (64056e7d) | build b | 224 | 235 | 1.59x | 5,210 | 128 | 15.9 | 286 | - | - | - | - | - | 224 tok/s live, 25 Dec |
| 7 | 2-bit, + route gate, Q4 arch, conv merge | v0.2.42 (64056e7d) | build n | 236 | 252 | 1.67x | 4,829 | 121 | 15.9 | 296 | - | - | - | - | - | 240 tok/s live, 26 Dec |
| 8 | 2-bit, + DFlash2 drafter | v0.2.42 (64056e7d) | build n | 256 | 270 | 1.81x | 4,671 | 110 | 15.9 | 301 | - | - | - | - | - | 259 tok/s live, 26 Dec |
| 9 | 2-bit, + R9700 verify paths | v0.2.42 (64056e7d) | build r | 278 | 292 | 1.97x | 4,675 | 90.3 | 15.9 | 290 | - | - | - | - | - | 284 tok/s live, 26 Dec |
| 10 | 2-bit, + R9700 prompt paths | v0.2.42 (64056e7d) | build r | 279 | 294 | 1.97x | 6,396 | 86.6 | 15.9 | 289 | - | - | - | - | - | about 285 tok/s live, 26 Dec |
| 11 | 2-bit, live engine (v0.2.42g) | v0.2.42 (64056e7d) | build r | 274 | 284 | 1.94x | 6,448 | 92.6 | 15.9 | 297 | 152/164 | 243/250 | 27/47 | 180 | 7.073 | 302 tok/s on the 7-kind drafter_eval, 27 Dec |
| 12 | 3-bit, latest Strata, default settings | v0.2.44 (464a7bde) | none | 138 | 138 | 0.98x | 5,075 | 219 | 15.9 | 235 | - | - | - | - | - |  |
| 13 | 2-bit, latest Strata, default settings | v0.2.44 (464a7bde) | none | 174 | 178 | 1.23x | 4,719 | 187 | 15.9 | 258 | 151/164 | 245/250 | - | - | - |  |
| 14 | 2-bit, latest Strata, our settings | v0.2.44 (464a7bde) | none | 241 | 235 | 1.70x | 4,643 | 145 | 15.9 | 302 | 151/164 | 243/250 | - | - | - |  |
| 15 | 2-bit, latest Strata, our settings and patch | v0.2.44 (464a7bde) | build r, on v0.2.44 | 274 | 284 | 1.94x | 6,470 | 92.4 | 15.9 | 297 | 150/164 | 242/250 | - | - | - |  |

Engine = the engine's own timing from its log (what `ab.py` reports); client = measured by this script over HTTP streaming. "Logged before" is what the repo's logs show from 23-26 Dec, measured on other prompts, for reference only.

Rows 12-14 are medians of four speed passes, the others of two: some of their passes ran up to 12% below the best one. Rows with experts in RAM (3-bit, and the default settings) use the CPU, so other work on the PC slows them; the cause of each slow pass was not confirmed.

## Head to head: 2-bit, live engine (v0.2.42g) vs 3-bit, our engine (v0.2.42q3s, safe switches)

Run 2026-12-28 19:06:16 AEDT on AMD Radeon RX 9070 XT, cachiest 7.3.8-1-cachyos. Script v1.0.

| Metric | 2-bit, live engine (v0.2.42g) | 3-bit, our engine (v0.2.42q3s, safe switches) | 3bit-ours vs 2bit-live |
|---|---|---|---|
| Generation (tok/s, client) | 284 | 146 | -48.7% |
| Generation (tok/s, engine log) | 274 | 145 | -47.0% |
| Prompt processing, ~512 tokens (tok/s) | 2,579 | 649 | -74.8% |
| Prompt processing, ~4,096 tokens (tok/s) | 4,668 | 1,550 | -66.8% |
| Prompt processing, ~32,768 tokens (tok/s) | 6,448 | 2,851 | -55.8% |
| Time to first token, ~32,768-token prompt (s) | 4.836 | 10.9 | +126.2% |
| Time to first token, short prompt (ms) | 92.6 | 192 | +106.9% |
| VRAM used, model loaded (GiB) | 15.9 | 15.8 | -0.6% |
| VRAM peak during the tests (GiB) | 15.9 | 15.8 | -0.2% |
| Board power while generating (W) | 297 | 238 | -19.8% |
| Generation per watt (tok/s per W) | 0.957 | 0.612 | -36.0% |
| Wikitext-2 perplexity (lower is better) | 7.073 | 7.190 | +1.7% |
| HumanEval pass@1 (%) | 92.7 (152/164) | 93.3 (153/164) | +0.6 pts |
| GSM8K accuracy (%) | 97.2 (243/250) | 97.6 (244/250) | +0.4 pts |
| Autumn 2026 contest problems solved (%) | 57.4 (27/47 in 180 min, 16 cut short) | 57.4 (27/47 in 307 min, 13 cut short) | +0.0 pts |

Paired, question by question:
- humaneval: 3bit-ours against 2bit-live +0.6 points (95% -1.5 to +2.7; 2 right only on 3bit-ours, 1 only on 2bit-live), within chance.
- gsm8k: 3bit-ours against 2bit-live +0.4 points (95% -1.7 to +2.5; 4 right only on 3bit-ours, 3 only on 2bit-live), within chance.
- contest: 3bit-ours against 2bit-live +0.0 points (95% -13.2 to +13.2; 5 right only on 3bit-ours, 5 only on 2bit-live), within chance.

How to read it:
- Generation is greedy, thinking off, the repo's 4 standard prompts, up to 512 tokens each. Client numbers include HTTP streaming; the engine-log row is the engine's own timing (the figure `ab.py` reports).
- Prompt processing = prompt tokens / time to first token, on fresh text with a unique first line, so no cache helps.
- Perplexity and KL come from llama.cpp's `llama-perplexity` on the GGUF file, the community-standard method. They measure the quantised weights, not Strata's kernels; the HumanEval and GSM8K rows go through the live Strata engine.
- Each model writes its own text, and speculative drafting makes speed depend on that text, so speed differences mix engine speed with how predictable each model's output is.

## What dashd recorded

| dashd session | Calls | Tokens in | Tokens out | First token p50 (s) | Response p50 (s) | Generation p50 (tok/s) |
|---|---:|---:|---:|---:|---:|---:|
| strata-bench:strata-avalanche-ladder-2bit-live | 519 | 113,445 | 2,934,578 | 0.153 | 0.731 | 410 |
| strata-bench:strata-avalanche-ladder-2bit-stock | 443 | 116,045 | 106,547 | 0.179 | 1.179 | 201 |
| strata-bench:strata-avalanche-ladder-2bit-stock-tuned | 48 | 25,464 | 11,855 | 0.113 | 1.750 | 236 |
| strata-bench:strata-avalanche-ladder-2bit-v0.2.42b | 41 | 20,983 | 11,337 | 0.117 | 2.057 | 235 |
| strata-bench:strata-avalanche-ladder-2bit-v0.2.42d | 41 | 20,971 | 11,840 | 0.108 | 1.684 | 252 |
| strata-bench:strata-avalanche-ladder-2bit-v0.2.42f | 44 | 24,819 | 12,362 | 0.085 | 1.399 | 293 |
| strata-bench:strata-avalanche-ladder-2bit-v0.2.42n | 43 | 24,263 | 12,361 | 0.119 | 1.946 | 252 |
| strata-bench:strata-avalanche-ladder-2bit-v0.2.42r | 44 | 25,340 | 11,851 | 0.085 | 1.411 | 275 |
| strata-bench:strata-avalanche-ladder-2bit-v44-ours | 454 | 79,354 | 109,509 | 0.151 | 0.635 | 430 |
| strata-bench:strata-avalanche-ladder-2bit-v44-stock | 511 | 172,810 | 124,276 | 0.178 | 1.317 | 188 |
| strata-bench:strata-avalanche-ladder-2bit-v44-stock-tuned | 503 | 132,819 | 122,719 | 0.168 | 0.840 | 320 |
| strata-bench:strata-avalanche-ladder-3bit-ours | 504 | 180,292 | 2,648,412 | 0.293 | 1.514 | 171 |
| strata-bench:strata-avalanche-ladder-3bit-stock | 45 | 28,588 | 12,358 | 0.191 | 3.491 | 143 |
| strata-bench:strata-avalanche-ladder-3bit-stock-tuned | 45 | 59,727 | 12,352 | 0.190 | 3.511 | 142 |
| strata-bench:strata-avalanche-ladder-3bit-v44-stock | 95 | 120,619 | 23,700 | 0.214 | 3.396 | 137 |
