# Benchmarks and Speed Limits: ~30-35B-A3B Qwen MoE on RX 9070 XT 16 GB (+ i5-10600K / 64 GB DDR4 hybrid)

Research date: 2026-12-09. Engine builds cited range from llama.cpp b8554 (Mar 2026) to b12980 (Dec 2026). The data is scattered: no clean llama-bench numbers exist for Qwen3-30B-A3B fully in VRAM on a *stock* RX 9070 XT. The Radeon AI PRO R9700 is used as the main stand-in because it uses the same Navi 48 / RDNA4 chip and the same 640 GB/s memory system, but with 32 GB.

Note on "Qwen4 35B A3B": this model exists. It was released on 2026-12-03, and llama.cpp names its architecture `qwen4exp` ([OINF](https://oinf.org/notes/running-qwen4-35b-a3b-on-rx-9070-xt); [computingforgeeks](https://computingforgeeks.com/run-qwen4-35b-a3b-locally/)). Its structure differs a lot from Qwen3-30B-A3B (details below), so its numbers are not interchangeable with Qwen3 or Qwen3.5 numbers.

## 1. Published benchmarks: RX 9070 XT and comparison GPUs (pp512 / tg128, Vulkan vs ROCm)

### Takeaway
A 35B-A3B model that fits fully in VRAM runs at roughly **120-160 t/s tg and 2,400-3,300 t/s pp512** on Navi 48 with Vulkan. Those numbers come from the 32 GB R9700. On a 16 GB 9070 XT, the reported full-VRAM runs need about 3-bit quants and show **~88-122 t/s tg** (Qwen3-Coder-30B / Qwen3.6-35B UD-IQ3_XXS, 32k context). When Q4 spills past 16 GB, tg drops to roughly **22-48 t/s**, depending on the offload split.

### Cited Findings
**RX 9070 XT measured (or community-reported) on this model class**
- llm-bench.io community runs on RX 9070 XT (llama.cpp, quant/context as listed, no flags given): Qwen3-Coder-30B-A3B UD-IQ3_XXS got pp 1,076-1,198 / tg 118.7-121.6 at 32k ctx. Qwen3-Coder-30B-A3B Q3_K_S got pp 515 / tg 60.1 (32k, llama.cpp) and pp 3,282 / tg 107.7 (Ollama, 8k, 100% GPU). Qwen3.6-35B-A3B UD-IQ3_XXS got pp 833.5 / tg 88.5 (32k). Qwen4-35B-A3B UD-Q8_K_XL got pp 926.7 / tg 72.9 at 262k ctx (Dec 7 2026; offload not listed, so it must be heavily offloaded). Qwen4 "rdna4-amd-infer" got pp 581.6 / tg 39.2 (64k). gpt-oss-20b got tg 132-144 for reference — [llm-bench.io RX 9070 page](https://llm-bench.io/hardware/rx-9070-9070-xt-9070-gre)
- RX 9070 XT, Qwen3-Coder-30B-A3B Q4_K_M (spills past 16 GB), llama.cpp b10068, Windows, i9-14900K: ROCm got pp 274 / tg 30.6 and Vulkan got pp 529 / tg 22.6. Offload settings were not stated (article Aug 9 2026) — [LocalAI Master](https://localaimaster.com/blog/rx-9070-xt-local-ai)
- RX 9070 XT, Qwen3-Coder-30B-A3B UD-Q4_K_XL, Vulkan, llama.cpp b9587, Windows, Ryzen 7 5700X3D, llama-bench pp256/tg64 n-cpu-moe sweep: 48 gave 71/21.2, 32 gave 101/29.6, 24 gave 121/35.5, 18 gave 159/44.5, **14 gave 180/47.4** (best), and 13 or lower ran out of memory — [MoonWork Lab](https://moonworklab.com/n-cpu-moe-tuning-30b-16gb-vram/) (Aug-Nov 2026)
- RX 9070 XT, Qwen4-35B-A3B UD-Q4_K_XL, llama.cpp b12980, Ryzen 5 7500F, 32 GB RAM, `--n-cpu-moe 20`, no mmap: ROCm 7.1.1 got pp512 1,327 / tg128 41.5 and Vulkan got pp512 1,330 / tg128 40.3 — [OINF, 2026-12-04](https://oinf.org/notes/running-qwen4-35b-a3b-on-rx-9070-xt)
- Generic 9070 XT capability on Llama 2 7B Q4_0 (llama.cpp scoreboards, mid-2026): Vulkan (RADV) got tg128 137.1 / pp512 5,036 and ROCm 7.2 got tg128 101.3 / pp512 5,055. The RX 9070 got Vulkan tg 119.7 / pp 3,164 and ROCm tg 114.5 / pp 2,382. The derived figure is ~81% of the 640 GB/s bandwidth used on Vulkan versus ~60% on ROCm — [runaihome](https://runaihome.com/blog/rdna4-vulkan-vs-rocm-local-llm-benchmark-2026/), citing [Vulkan scoreboard #10879](https://github.com/ggml-org/llama.cpp/discussions/10879) and [ROCm scoreboard #15021](https://github.com/ggml-org/llama.cpp/discussions/15021)
- 9070 XT, Qwen3 4B, Vulkan, tg128 171.08 — [llama.cpp issue #17751](https://github.com/ggml-org/llama.cpp/issues/17751) (from search snippet)
- No standalone 9070 XT numbers appear in the main RDNA4 thread. The only 9070 XT reports there are qualitative: dual 9070 XT with Lemonade ROCm gave faster tg, while Vulkan kept prefill up better — [llama.cpp discussion #21043](https://github.com/ggml-org/llama.cpp/discussions/21043)

**R9700 (same Navi 48 die, 640 GB/s, 32 GB) as the full-VRAM proxy**
- Qwen3.5-35B-A3B UD-Q4_K_XL, Vulkan RADV, b8554, Mesa 25.2.8: tg128 147.8, pp512 2,404, pp8192 2,262 (stock). With `-ub 2048 -b 16384`: pp2048 3,074. AMDVLK with tweaks: tg128 up to 163.7, but pp is lower (~1,830 stock) — [#21043](https://github.com/ggml-org/llama.cpp/discussions/21043)
- A second R9700 system (i9-9900K, **PCIe 3.0**), b8555-b8740, Mesa 26.0.x: tg128 153-156, pp512 ~3,300, pp2048 ~3,970 with ub2048 — [#21043](https://github.com/ggml-org/llama.cpp/discussions/21043)
- Qwen3-30B-A3B Q4_K_M, R9700 Vulkan, commit c5a778891, `-fa 1 -ngl 99`: **pp512 3,032.6 / tg128 183.5** — [discussion #19890](https://github.com/ggml-org/llama.cpp/discussions/19890). Another user got ~159 t/s tg — [#21043](https://github.com/ggml-org/llama.cpp/discussions/21043)
- Qwen3-Coder-30B-A3B on R9700: Vulkan ~140 t/s versus ROCm ~105 t/s tg — [#19890](https://github.com/ggml-org/llama.cpp/discussions/19890)
- Comparison: Qwen3.5-35B-A3B UD-Q4_K_XL, Feb 2026, commit 244641955, q8_0 KV. RTX 5090 (CUDA) got pp512 7,026 / tg 194. R9700 (Vulkan, Windows) got pp512 2,713 / tg 127.4. RTX 3090 Ti mainline Q4_0 got pp1024 4,891 / tg128 142.9 — [#19890](https://github.com/ggml-org/llama.cpp/discussions/19890)
- Comparison: 7900 XTX with the hipfire engine, Qwen3.5-35B-A3B MQ4 (19 GB), ~148 t/s — [hipfire HF page](https://huggingface.co/hipfire-models/qwen3.5-35b-a3b)
- Comparison: Qwen4-35B-A3B on RTX 4090, llama.cpp, 158 t/s, or 178 with 1 MTP draft token (search snippet) — [akitaonrails](https://akitaonrails.com/en/2026/12/04/llm-open-source-benchmark-qwen-4-35b-the-new-champion/). On RTX 5090, UD-Q4_K_XL got 174.9, or 224.0 with MTP — [Unsloth Qwen4 docs](https://unsloth.ai/docs/models/qwen4)
- Comparison: a 16 GB RTX 5070 Ti with 32 GB RAM is estimated at ~25-35 t/s on Qwen3.6-35B UD-Q4_K_M with offload (a guide figure, not a measured llama-bench) — [InsiderLLM guide](https://insiderllm.com/guides/best-way-run-qwen-3-6-35b-moe-locally/)

**Vulkan tuning notes for RDNA4** — all from [#21043](https://github.com/ggml-org/llama.cpp/discussions/21043)
- `-b 16384 -ub 2048` gave about +29% pp2048 on RADV
- `GGML_VK_DISABLE_MMVQ=1` gave about +0.5-1% tg
- Newer Mesa raised prefill substantially
- Do not disable fusion (about -18.5% tg)
- Build with a current Vulkan SDK, because an old glslc caused a regression
- Set `VK_ICD_FILENAMES` explicitly

### Inferences
- The 9070 XT and R9700 share the same die, CU count and 640 GB/s bus. So a model that *fits* in 16 GB should hit about the same t/s on the 9070 XT as on the R9700, scaled by the bytes per token of the quant used. A ~13 GB IQ3-class quant should run at **~120-170 t/s tg**. The ~120 t/s llm-bench.io reports (32k ctx) are consistent with this.
- Vulkan (RADV) generally gives higher tg than ROCm on RDNA4 when everything sits in VRAM. With CPU offload, ROCm sometimes gives higher tg and Vulkan higher pp (LocalAI Master). OINF found the two roughly equal on Qwen4.
- Fully in VRAM at 4-bit is **not possible** on 16 GB for any of these models. Qwen3-30B-A3B Q4_K_M is ~18.6 GB, Qwen3.5-35B UD-Q4_K_XL is 18.3 GiB, and Qwen4 Q4_K_XL is 24.7 GB plus an 11.5 GB engram table.

### Gaps
- No clean llama-bench pp512/tg128 for plain Qwen3-30B-A3B or Qwen3.5-35B-A3B fully in VRAM (IQ3/Q3) on a stock RX 9070 XT, with build and flags stated.
- No direct 9070 non-XT, 7900 XT, 4070 Ti or 5070 Ti llama-bench numbers on these exact models were found in this session.
- The llm-bench.io entries give no flags, offload or build details.

## 2. Hybrid offload reports (--n-cpu-moe / -ot exps=CPU) on 16 GB GPUs

### Takeaway
Measured 9070 XT hybrid runs at Q4 reach **~40-48 t/s tg**. These are Qwen3-Coder-30B Q4_K_XL at n-cpu-moe 14, and Qwen4 Q4_K_XL at n-cpu-moe 20-23 on a DDR5 AM5 box. Prefill ranges from **~180 t/s** (small pp256 batches, Vulkan, Windows) to **~1,300-2,600 t/s** (pp512-pp4096 with `-ub 2048`, PCIe 4/5 platform). No measured runs with **DDR4 dual-channel plus PCIe 3.0** exist. On the user's platform, expect tg at roughly 60-75% of the DDR5 figures and noticeably lower pp (section 3).

### Cited Findings
- **Qwen4-35B-A3B UD-Q4_K_XL on RX 9070 XT** (Ryzen 5 7500F, 32 GB RAM, speed not stated; AM5 implies DDR5; llama.cpp b12980; ROCm 7.1.1; Dec 4 2026) — [OINF](https://oinf.org/notes/running-qwen4-35b-a3b-on-rx-9070-xt):
  - Headline command: `--cpu-moe --moe-cache-mib 9216 --moe-cache-cpu-share 0 --load-mode mmap --lazy-mode on -ot per_layer_token_embd=CPU -c 65536 -fa on -ub 2048 -b 2048 --spec-type draft-mtp --spec-draft-n-max 2`. The engram table stays on disk or CPU.
  - Speeds at 64k with MTP 2: code 62.5, math 65.3, prose 51.5 t/s tg. Without MTP: 44-48 t/s. Prefill on a 16k prompt: 1,665 t/s with MTP, 1,833 without. Before tuning: ~40 t/s and pp512 664-1,138.
  - `--n-cpu-moe 23` at 64k gave prefill 2,094 and code/math 52/54 with MTP.
  - pp4096 at `-ub 512 / 1024 / 2048`: 1,488 / 2,178 / 1,924 at n-cpu-moe 20, and 1,429 / 2,117 / **2,594** at n-cpu-moe 22. `-ub 4096` ran out of memory.
  - Threads: 5-8 gave tg 41.5-42.5, while 12 threads dropped it to 36.3. ROCm `balanced` governor collapsed pp. `--load-mode mmap` halved pp512 (664 vs 1,327 on Vulkan). `--no-host` on Vulkan cost decode (22.9-29.6 vs 39-40).
  - RustingStrata 1.5.0, an alternative engine with a built-in bench: Vulkan decode ~101 t/s and prefill 2,620 at 8k, 2,050 at 32k. It keeps 5,720 of 10,240 experts on GPU.
- **Qwen3-Coder-30B-A3B UD-Q4_K_XL on RX 9070 XT**, Vulkan, b9587, Windows, 5700X3D (AM4, so likely DDR4), 32 GB RAM (speed not stated): best tg64 was 47.4 / pp256 180 at n-cpu-moe 14 — [MoonWork Lab](https://moonworklab.com/n-cpu-moe-tuning-30b-16gb-vram/). The same article saw a silent pp cliff on a 2080 Ti: pp256 fell from 324 to 128 when going from n-cpu-moe 20 to 18, suspected to be driver spill into shared memory.
- RTX 3060 12 GB, Xeon E5-2650 v4, 31 GB DDR4, Qwen3.6-35B UD-IQ3_XXS, 64k ctx, q8_0 KV: `-ncmoe 25/30/35` gave 22.9 / 21.1 / 19.7 t/s (a blended rate that includes prefill) — [jeanfbrito, May 2026](https://jeanfbrito.github.io/posts/running-qwen3.6-35b-moe-rtx3060-ncmoe/)
- RTX 3070 8 GB, 16 GB RAM, Qwen3.5-35B IQ2_XXS: 29.9 t/s tg after 770 tuning experiments, versus a 6.1 t/s naive baseline. 16 threads gave 3.7 t/s, so too many threads hurts badly — [dev.to AlexChen](https://dev.to/alexchen31337/770-experiments-to-squeeze-30-toks-out-of-a-35b-moe-model-on-a-500-gpu-4il5)
- RTX 3060 with DDR4-2133, 35B MoE: 28 t/s, or 39 tuned. A 12 GB GPU raising n-cpu-moe went from 17 to 34 t/s. These are search snippets — [buttondown/insiderllm](https://buttondown.com/insiderllm/archive/nineteen-gigabytes-of-my-3090-sat-empty-the-3060/); [aiweekly](https://aiweekly.co/alerts/qwen3-moe-cpu-expert-offload-doubles-decode-speed-on-12gb-vram)
- Guide starting points for `--n-cpu-moe`: ~32 on 12 GB, ~20 on 16 GB, 0 on 24 GB — [llmhardware.io](https://llmhardware.io/guides/moe-hybrid-gpu-cpu-offloading-guide)
- The Qwen4 docs list `--moe-cache-mib` decode speeds by VRAM: 16 GB gave 127 t/s versus 70 without the cache. Hardware and quant are not specified, so treat these as vendor-doc figures — [Unsloth Qwen4 docs](https://unsloth.ai/docs/models/qwen4)

### Inferences
- For the user (i5-10600K, 6C/12T, DDR4, PCIe 3.0): use `-t 6` or close to it, since more threads hurt in two independent reports. Start at `--n-cpu-moe` ~14-20 for Q4 on Qwen3-30B (48 layers), or ~20-23 for Qwen4 (40 layers), and lower it until just before OOM. Keep `--load-mode` non-mmap or no-mmap for speed when RAM allows; 64 GB is enough.
- The OINF box uses DDR5 (AM5), roughly 2x the user's DDR4 bandwidth, and PCIe 5.0 x16, 4x the user's link. So OINF's tg of 40-48 (no MTP) would likely land around **~28-38 t/s** on DDR4-3200/3600. Its pp of 1,300-2,600 would likely drop to roughly **~600-1,500 t/s** at ub 2048. These are estimates; see section 3.

### Gaps
- No measured Qwen3/3.5/4 A3B hybrid runs on any 16 GB GPU **with known DDR4 dual-channel speed and PCIe 3.0**.
- No Q5/Q6/Q8 hybrid measurements on 16 GB cards found. Those rows below are theoretical only.

## 3. Theoretical speed limits: bandwidth, bytes per token, PCIe 3.0

### Takeaway
The GPU-only ceiling for a ~3B-active model at Q4 is ~300+ t/s, and real runs reach ~50-60% of it (150-180 t/s). With offload, decode is set almost entirely by how many expert bytes per token are read from DDR4 (~40-45 GB/s effective). On the user's platform, prefill with offloaded experts is limited by **PCIe 3.0 x16 (~12-13 GB/s real)**, because each ubatch streams the CPU-held experts to the GPU. Large `-ub` (2048-4096) is essential.

### Cited Findings
- RX 9070 XT rated bandwidth is 640 GB/s. Llama 2 7B Q4_0 at 137 t/s on Vulkan implies ~520 GB/s (81%) — [runaihome](https://runaihome.com/blog/rdna4-vulkan-vs-rocm-local-llm-benchmark-2026/)
- An R9700 Qwen3-30B-A3B Q4_K_M write-up claims 183 t/s is "92% of theoretical bandwidth limit". That figure depends on the author's byte accounting — search snippet referencing [#21043](https://github.com/ggml-org/llama.cpp/discussions/21043)
- How op offload works: when a batch is at least `GGML_OP_OFFLOAD_MIN_BATCH` (default 32) tokens, llama.cpp copies the CPU-assigned weights to the GPU per batch. Transfer cost scales with the weight held on the CPU. The guide suggests raising the threshold or using batches of "several hundred" tokens or more on slow links, and the author uses `-b 4096 -ub 4096` — [Doctor-Shotgun HF guide, Jan 2026](https://huggingface.co/blog/Doctor-Shotgun/llamacpp-moe-offload-guide)
- Example of the PCIe toll: a 32K prompt at 512-token ubatches makes 64 PCIe trips of the offloaded experts. On a 3060, stock settings took 208 s to first token versus 75-80 s tuned — [InsiderLLM](https://insiderllm.com/guides/strata-vs-llama-cpp-rtx-3060/)
- Link width matters even with everything in VRAM. An R9700 in an x16 slot got 85 t/s versus 67 t/s in an x4 chipset slot (Qwen3.5-35B Q4_K_XL, 8k ctx) — [#19890](https://github.com/ggml-org/llama.cpp/discussions/19890). A PCIe 3.0 R9700 host (i9-9900K) still reached tg128 153-156 and pp512 ~3,300 when fully in VRAM — [#21043](https://github.com/ggml-org/llama.cpp/discussions/21043). So PCIe 3.0 x16 is not a problem *without* offload.
- OINF's pp4096 jumped from 1,429 to 2,594 going from `-ub 512` to `-ub 2048` at n-cpu-moe 22 (PCIe 4/5 platform). This confirms that ubatch size amortizes expert transfer — [OINF](https://oinf.org/notes/running-qwen4-35b-a3b-on-rx-9070-xt)
- Qwen4 is 40 layers with 256 routed experts plus 1 shared, 8 active, ~3B active (~3.8B including shared parts). It carries a ~20.5B n-gram engram table of which only 16 rows are read per token, so it can live on SSD or CPU via `-ot per_layer_token_embd=CPU --lazy-mode on`. "Weights in RAM/VRAM" by quant: 2-bit 12-13 GB, 3-bit 17-19 GB, 4-bit 20.5-24.7 GB, 6-bit 30.5 GB, 8-bit 40.5 GB — [flaviocopes deep dive](https://flaviocopes.com/qwen4-35b-a3b.md). Unsloth recommends 2-3-bit (UD-Q3_K_XL) for a 16 GB GPU such as the RX 9070 XT — [Unsloth Qwen4 docs](https://unsloth.ai/docs/models/qwen4)

### Inferences (worked estimates; arithmetic by the researcher, not sourced measurements)
Assumptions:
- **DDR4.** The i5-10600K's official memory spec is DDR4-2666 (2ch = 42.7 GB/s); XMP DDR4-3200 gives 51.2 GB/s and DDR4-3600 gives 57.6 GB/s theoretical. Real CPU read bandwidth is usually ~75-85% of that, so ~40-48 GB/s at 3200-3600. The 2666 spec comes from Intel ARK, not fetched this session.
- **PCIe 3.0 x16.** 15.75 GB/s theoretical, ~12-13 GB/s real.
- **Qwen3-30B-A3B shape** (from its public config, not fetched this session): 48 layers, 128 experts / 8 active, hidden 2048, expert FFN 768. That gives ≈4.7M params per expert, ≈1.8B active expert params per token (~29B total in experts), plus ~1.3B of attention, embedding and router per token. Qwen3.5/4 differ in detail but are in the same ~3-3.8B-active band.

Decode ceilings (GPU at ~640 GB/s; CPU at ~42 GB/s effective DDR4-3200). Real-world numbers usually land at 50-70% of these ceilings:

| Config (Qwen3-30B-A3B class) | Approx. file | Expert share on CPU (16 GB GPU, ~4k-32k ctx) | CPU bytes/token | Decode ceiling | Realistic tg |
|---|---|---|---|---|---|
| IQ3_XXS / Q3_K_S, fully VRAM | ~12-13.5 GB | 0% | 0 | ~400+ t/s (GPU) | **~100-160** (reported 9070 XT: 88-122 at 32k ctx) |
| Q4_K_M / Q4_K_XL hybrid | ~18-19 GB | ~25-35% | ~0.3-0.4 GB | ~80-100 t/s | **~35-50** (measured on 9070 XT: 47 with a 5700X3D) |
| Q5_K_M hybrid | ~21.5 GB | ~40-45% | ~0.55 GB | ~60 t/s | **~28-40** |
| Q6_K hybrid | ~25 GB | ~50-55% | ~0.75 GB | ~45 t/s | **~22-32** |
| Q8_0 hybrid | ~32.5 GB | ~60-65% | ~1.2 GB | ~30 t/s | **~16-24** |
| All experts on CPU (`--cpu-moe`), Q4 | — | 100% | ~1.1 GB | ~35 t/s | **~18-25** (9070 XT, n-cpu-moe 99, Q4: 17.9 measured) |

The last row's measured 17.9 t/s comes from the [MoonWork Lab](https://moonworklab.com/n-cpu-moe-tuning-30b-16gb-vram/) search snippet.

Prefill with offload on PCIe 3.0. Per ubatch, the CPU-held experts (S GB) cross the bus at ~12.5 GB/s, so the transfer ceiling is about ub × 12.5 / S tokens/s:

| Quant | S (experts on CPU) | ub 512 | ub 2048 | ub 4096 |
|---|---|---|---|---|
| Q4 | ~5-6 GB | ~1,100-1,300 | ~4,500 | ~9,000 |
| Q6 | ~12 GB | ~530 | ~2,100 | ~4,300 |
| Q8 | ~20 GB | ~320 | ~1,300 | ~2,600 |

- Combined with GPU compute (~2,500-3,300 t/s at pp512-pp2048 fully in VRAM on Navi 48), these suggest roughly the following on the user's box: Q4 hybrid **~800-1,800 t/s**, Q6 **~500-1,200 t/s**, Q8 **~300-900 t/s**, with larger ub at the high end. The trade-off is that larger ub costs VRAM and forces more experts onto the CPU, which slows tg. This matches the OINF and MoonWork observation that the pp optimum and the tg optimum differ.
- Prompts shorter than the op-offload threshold, or small ubatches, run the CPU-held experts on the 6-core CPU instead. That yields only **~50-200 t/s** prefill (compare MoonWork pp256 of 71-180 on 9070 XT Vulkan).

### Gaps
- The CPU-side efficiency of llama.cpp on Comet Lake (AVX2, no AVX-512) for MoE expert matmuls is unmeasured. Real DDR4 bandwidth on the user's specific DIMMs is unknown; they should check it with a STREAM or AIDA test.
- No published measurement isolates PCIe 3.0 versus 4.0 in an offloaded MoE prefill on RDNA4.

## 4. Speed degradation with context length

### Takeaway
Qwen3.5, Qwen3.6 and Qwen4 A3B use a 3:1 Gated DeltaNet / full-attention hybrid, so tg drops only **~5-10% at 32k-64k** and pp drops ~20-30% at 32k. Qwen3-30B-A3B is all-full-attention GQA, so its KV cache and per-token attention cost grow much faster with context. Expect noticeably steeper degradation, and the KV VRAM it consumes pushes more experts to the CPU at 32k-64k.

### Cited Findings
- Qwen4 attention layout: 30 Gated DeltaNet linear-attention layers (no growing KV) plus 10 QSA full-attention layers with 2 KV heads. Native context is 1M — [flaviocopes](https://flaviocopes.com/qwen4-35b-a3b.md)
- Qwen4 on 9070 XT, `--n-cpu-moe 20`, llama-bench ROCm (Vulkan in parentheses) — [OINF](https://oinf.org/notes/running-qwen4-35b-a3b-on-rx-9070-xt):
  - pp512: 1,327 (1,330) at depth 0, 1,191 (1,207) at 32k, 1,079 (1,099) at 64k
  - tg128: 41.5 (40.3) at depth 0, 39.3 (37.8) at 32k, 37.5 (35.9) at 64k
- Qwen4 on 9070 XT at larger contexts, measured in llama-server ([OINF](https://oinf.org/notes/running-qwen4-35b-a3b-on-rx-9070-xt)):
  - Context settings: 64k needed n-cpu-moe 23, 128k needed 28, and 256k needed 37. These gave 16k-prompt prefill of 2,094, 1,763 and 1,446, and code decode of 52, 39 and 33 (with MTP).
  - The KV cache is f16, 1.6 GiB at 64k.
  - Filling 128k (a 126k-token prompt) took 93 s at 1,357 t/s, then decode ran at 31.2 t/s.
  - 256k ran out of memory on the second agent request.
- Qwen3.5-35B-A3B on R9700 Vulkan, q8_0 KV: pp went from 2,713 at 512 to 2,546 at 4k, 2,196 at 16k and 1,877 at 32k (about -31%) — [#19890](https://github.com/ggml-org/llama.cpp/discussions/19890)
- Qwen3.5-35B on R9700: tg128 147.8 versus tg2048 143.9 — [#21043](https://github.com/ggml-org/llama.cpp/discussions/21043)
- Qwen3-30B-A3B class, Q8_0 on DGX Spark: tg 45.7 at depth 0 versus 38.1 at 8k depth (about -17% already at 8k) — search snippet, likely from [Framework/Strix Halo or NVIDIA forum results](https://forums.developer.nvidia.com/t/vulkan-as-alternative-backend-for-llama-cpp/363516) (source page not verified)
- Dense hybrid comparison: Qwen3.6-27B on ROCm, q4_0 KV, went from pp 960 / tg 42.8 at 3.7k to pp 756 / tg 30.4 at 47.7k — [#21043](https://github.com/ggml-org/llama.cpp/discussions/21043)

### Inferences
- Qwen3-30B-A3B KV size (from the public config, not fetched): 48 layers × 4 KV heads × 128 dim × 2 (K,V) × 2 bytes ≈ 96 KiB per token at f16. That is ≈3 GiB at 32k and ≈6 GiB at 64k, or half that with q8_0 KV. On a 16 GB card, 64k ctx costs ~3-6 GB that would otherwise hold experts. Expect Q4 hybrid tg to drop from ~45 at 4k to roughly ~30-38 at 32k and ~25-30 at 64k. Qwen3.5/4 should hold ~35-45 at 64k (no MTP), per OINF.
- For long-context work (64k+), Qwen3.5, 3.6 or 4 A3B is clearly preferable to Qwen3-30B-A3B on 16 GB.

### Gaps
- No direct Qwen3-30B-A3B tg/pp versus depth measurements on RDNA4 were found.

## 5. Speculative decoding / MTP speedups on this model class

### Takeaway
MTP helps **most when decode is memory-bound on the CPU side** (hybrid offload): about +25-35% on code/math, small on prose. When the MoE is fully in VRAM, gains are small (~6-7% on R9700 Qwen3.6-35B) to moderate (~28% on RTX 5090 Qwen4). Dense 27B models gain 1.6-2x.

### Cited Findings
- Qwen4 on 9070 XT hybrid, n-cpu-moe 21, MTP experts kept in RAM ([OINF](https://oinf.org/notes/running-qwen4-35b-a3b-on-rx-9070-xt)):
  - With no drafts: code 40.1 / prose 38.8 / math 42.0 t/s
  - With 1 draft: 50.5 / 41.8 / 51.8 (acceptance 0.91 / 0.58 / 0.96)
  - With 2 drafts: 52.3 / 40.8 / 54.1
  - With 3 drafts: 45.2 / 32.9 / 50.1
  - MTP costs ~10% prefill (1,665 versus 1,833).
  - The DFlash2 drafter (needs an unmerged PR) did no better overall.
- Qwen4 MTP via `--spec-type draft-mtp --spec-draft-n-max 2` is reported at ~1.2-1.4x — [flaviocopes](https://flaviocopes.com/qwen4-35b-a3b.md). Unsloth reports RTX 5090 174.9 → 224.0 (+28%), M5 Max 91.2 → 118.5, and recommends depth 2 — [Unsloth](https://unsloth.ai/docs/models/qwen4)
- Qwen3.6-35B-A3B Q8 on dual R9700 Vulkan: tg128 72.8 → 83.9 with MTP-2 (~6-7% net), and MTP lowers prefill ~10-15%. Dense Qwen3.6-27B on a single R9700 went 28.2 → 47.4 tg (1.6-2x) — [#21043](https://github.com/ggml-org/llama.cpp/discussions/21043)
- Qwen4 on RTX 4090: 158 → 178 t/s with 1 MTP draft (search snippet) — [akitaonrails](https://akitaonrails.com/en/2026/12/04/llm-open-source-benchmark-qwen-4-35b-the-new-champion/)

### Inferences
- On the user's DDR4 hybrid setup, decode is even more CPU-bandwidth-bound than on OINF's DDR5 box, so MTP-1 or MTP-2 should give a similar or larger relative gain (~+25-35% on code). A plausible result is Qwen4 Q4 hybrid at ~30-35 t/s rising to ~38-45 t/s with MTP on code tasks.
- Qwen3-30B-A3B has no built-in MTP head. Speculation would need a separate small draft model (e.g., Qwen3-0.6B/1.7B). No measurements of that on RDNA4 were found.

### Gaps
- No measurements of draft-model speculative decoding (non-MTP) for Qwen3-30B-A3B on RDNA4.
- No MTP measurements on DDR4 or PCIe 3.0 platforms.
