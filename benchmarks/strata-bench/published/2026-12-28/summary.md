# Strata benchmark: 2-bit, live engine (v0.2.42g) vs 3-bit, our engine (v0.2.42q3s, safe switches)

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
