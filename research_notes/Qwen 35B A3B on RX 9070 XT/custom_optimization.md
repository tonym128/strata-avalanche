# Custom Inference Software/Kernels vs Tuning Existing Tools: Qwen ~35B-A3B MoE on RX 9070 XT 16 GB (gfx1201) + i5-10600K + 64 GB DDR4

Research date: 2026-12-09. Note on model naming: an AMD article titled "Qwen4-35B-A3B on AMD Instinct GPUs: Day 0 support and optimization" exists ([AMD](https://amd.com/en/developer/resources/technical-articles/2026/day-0-support-for-qwen-4-0-on-amd-instinct-gpus.html)), but the page timed out twice, so its architecture details could not be confirmed. Nearly all consumer benchmarks found are for the predecessors Qwen3.5-35B-A3B / Qwen3.6-35B-A3B (hybrid Gated DeltaNet + attention, MoE, about 3B active, built-in MTP head). The notes assume "Qwen4 35B A3B" behaves about the same. That assumption is not verified.

## Q1: How close do llama.cpp Vulkan/ROCm kernels get to the 9070 XT's memory bandwidth for MoE decode? RDNA4 WMMA/FP8/INT8 status?

### Takeaway
With all weights in VRAM, llama.cpp reaches about 56-61% of the 640 GB/s peak on 35B-A3B MoE decode. Dense models reach about 80%. So in theory a perfect GPU kernel could add about 1.3-1.4x. But a Q4 35B-A3B model does not fit in 16 GB, so this user's real bottleneck is the CPU/DDR4 side of the offload. Better GPU kernels would barely change end-to-end tokens/s.

### Cited Findings
- R9700 (same Navi 48 / gfx1201 die and 640 GB/s as the 9070 XT, but 32 GB), Qwen3.5-35B-A3B UD-Q4_K_XL fully in VRAM, llama.cpp Vulkan: stock RADV tg128 147.8 t/s, AMDVLK 153.2, AMDVLK + `rm_kq=1` + graphics queue 163.7 t/s (Mar 2026). — [llama.cpp discussion #21043](https://github.com/ggml-org/llama.cpp/discussions/21043)
- The same thread's bandwidth estimate: 35B MoE at about 163.8 t/s is about 393 GB/s of 640 (61%), and RADV at 149.5 t/s is about 359 GB/s (56%). Dense models reached 79-83%. The OP blames expert-routing dispatch overhead for the gap and says flags did not move the ceiling. — [#21043](https://github.com/ggml-org/llama.cpp/discussions/21043)
- Other R9700 results: Mesa 26.0.3 + `GGML_VK_ALLOW_GRAPHICS_QUEUE=1` gave tg128 153-156 t/s. Qwen3-30B-A3B Q4_K_M gave about 159 t/s. Mesa 25.3.6 gave +48% pp2048 on MoE. — [#21043](https://github.com/ggml-org/llama.cpp/discussions/21043)
- Kernel-level findings from that thread:
  - Disabling op fusion cost 18.5% of MoE decode, so fusion already matters a lot.
  - `rm_kq=1` (fewer VGPRs) gave +1-2% on MoE.
  - `GGML_VK_DISABLE_MMVQ=1` gave +0.8%.
  - Coopmat had no effect on RADV MoE decode.
  - The ACO compiler emits about 31 redundant `s_wait_kmcnt` per Q4_K GEMV shader.
  - An old glslc caused a severe regression.
  — [#21043](https://github.com/ggml-org/llama.cpp/discussions/21043)
- The thread says Vulkan beats ROCm on MoE models with under 20B active parameters. — [#21043](https://github.com/ggml-org/llama.cpp/discussions/21043)
- On a 7B dense model on the 9070 XT, Vulkan tg 137 t/s is about 81% of 640 GB/s, and ROCm 7.2 at 101 t/s is about 60%. ROCm 7.2 supports gfx1201 natively. Pre-ROCm-7 builds could not use WMMA on RDNA4. The rocWMMA FA build flag `-DGGML_HIP_ROCWMMA_FATTN=ON` is recommended. Don't use `HSA_OVERRIDE_GFX_VERSION`. — [runaihome](https://runaihome.com/blog/rdna4-vulkan-vs-rocm-local-llm-benchmark-2026/)
- Spilled MoE on the 9070 XT reverses the backend picture:
  - Qwen3.6-35B-A3B Q4_K_M, `-ncmoe 40`, 5950X + DDR4-3200: Vulkan 333 pp / 29.3 tg; ROCm 706 pp.
  - With ROCm at `-ncmoe 24`: 1616 pp / 39.0 tg.
  - At 131K context depth: 22.2 tg.
  - The author retired Vulkan for offloaded MoE. A DDR5 9800X3D re-run was reported +23-37% for the same sweeps, which shows how RAM-bound this is.
  — [kr4ckhe4d/local-llm-benchmarks](https://github.com/kr4ckhe4d/local-llm-benchmarks)
- Qwen3-Coder-30B-A3B (~18 GB, spills) on the 9070 XT: ROCm 30.6 tg vs Vulkan 22.6 tg; Vulkan prefill 529 vs ROCm 274. These figures come from a search summary and the conflicting prefill direction was not checked. — [localaimaster / search summary](https://localaimaster.com/blog/rx-9070-xt-local-ai)
- WMMA-MMQ integer kernels for RDNA4 were proposed in llama.cpp PR #17156. An RDNA3 port (#17576) was merged. RDNA4-only FP8/BF8 WMMA ops sit behind gfx12 guards. No llama.cpp FP8 MMQ path for gfx1201 was found. — [PR #17156](https://github.com/ggml-org/llama.cpp/pull/17156), [PR #17495](https://github.com/ggml-org/llama.cpp/pull/17495), [PR #17576](https://github.com/ggml-org/llama.cpp/pull/17576)
- AMD GPUOpen publishes a two-part WMMA programming guide for RDNA4. — [GPUOpen part 1](https://gpuopen.com/learn/wmma-guide-amd-rdna-4-gpus-part-1/)
- vLLM on gfx1201: FP8 has been reported to silently dequantize to FP32 (vllm issue #28649). A community post shows native FP8 WMMA via Triton with AITER disabled. On the 9070 XT, Qwen3.5-9B ran at 62 t/s on llama.cpp Vulkan vs 48 t/s on vLLM ROCm, but the quants differed. — [runaihome](https://runaihome.com/blog/rdna4-vulkan-vs-rocm-local-llm-benchmark-2026/), [vLLM forum](https://discuss.vllm.ai/t/native-fp8-wmma-support-for-amd-rdna4-rx-9070-xt-r9700-in-vllm/1900), [digtvbg](https://digtvbg.com/blog/llama-server-vulkan-rdna4-vllm-rocm-benchmark/)

### Inferences
- Rough ceiling if the whole model fit in VRAM: about 2 GB of active weights per token at Q4 (per [zolotukhin.ai](https://zolotukhin.ai/blog/2026-04-28-why-speculative-decoding-does-not-net-out-on-qwen-35b-a3b/)) against 640 GB/s gives about 300 t/s raw upper bound. Attention/KV, router, and DeltaNet state reads plus launch overhead push it lower. llama.cpp's 150-164 t/s suggests a realistic custom-kernel gain of about 1.2-1.4x, and only in the all-in-VRAM case.
- For this user (16 GB, Q4 model of about 20 GB): per-token time ≈ GPU part (~4-5 ms) + CPU part. The CPU part reads the offloaded share of active expert bytes from dual-channel DDR4. Standard spec, not sourced here: the i5-10600K officially supports DDR4-2666, about 42.7 GB/s theoretical, roughly 30-35 GB/s achievable. The CPU part dominates (Amdahl's law). That fits about 39 t/s on 5950X/DDR4-3200 at `-ncmoe 24`. Even infinitely fast GPU kernels would gain only about 10-20% here.
- RDNA4 FP8/INT8 WMMA mostly speeds up prefill and batched compute. Batch-1 decode is bandwidth-bound and gains little from FP8 matrix cores, unless FP8 weights replace larger formats, and they don't replace Q4.

### Gaps
- No benchmark of a 9070 XT running Qwen 35B-A3B with ROCm vs Vulkan on a recent (Q4 2026) build using a PCIe 3.0 / Comet Lake host.
- PR #17156's merge status and before/after numbers were not confirmed.
- Qwen4-35B-A3B's architecture is unverified: whether it keeps DeltaNet and MTP, and its expert count. The AMD page timed out.

## Q2: Advanced techniques and measured gains (spec decoding, MTP, n-gram, EAGLE, expert caching, KTransformers, ik_llama.cpp, custom quants)

### Takeaway
Two existing llama.cpp features are the main levers. The built-in MTP head (`--spec-type draft-mtp`, merged May 2026) gives modest but real gains on this MoE, about +5-15% and up to 1.5-2x in vendor claims. The MoE expert cache (`--moe-cache-mib`, merged Oct 2026) can give 1.3-2.5x over a plain CPU-expert offload, but only when the hit rate is about 75% or higher, and PCIe 3.0 makes misses expensive. Generic small draft models and n-gram drafting measured no net gain on 35B-A3B.

### Cited Findings
- **MTP**:
  - Unsloth says MTP speculative decoding was merged into llama.cpp on 16 May 2026, claims about 1.5-2x generation, and notes the flag was renamed `--spec-type mtp` → `--spec-type draft-mtp` on 2026-05-13. — [unsloth/Qwen3.5-35B-A3B-MTP-GGUF](https://huggingface.co/unsloth/Qwen3.5-35B-A3B-MTP-GGUF)
  - Measured on dual R9700, Qwen3.6-35B-A3B Q8: baseline tg2048 83.2, MTP-1 89.9 (+8%), MTP-2 tg128 83.9 vs 72.8 (+15%, 94.3% acceptance). pp8192 dropped from 4122 to 3009 (-27%). MoE gains less from MTP than dense. — [#21043](https://github.com/ggml-org/llama.cpp/discussions/21043)
  - Positive report on an RTX 5090: MTP nearly doubled MoE throughput, to 267 t/s on a 35B-A3B. — [dev.to](https://dev.to/prospectorlabs/267-toks-local-inference-on-rtx-5090-llamacpp-mtp-qwen3-35b-a3b-moe-2m6p)
- **Draft models and n-gram**:
  - A public benchmark ran 19 llama.cpp configurations on an RTX 3090 with Qwen3.6-35B-A3B: n-gram cache, n-gram modulated, and a Qwen3.5-0.8B draft. None beat baseline.
  - The analysis behind it (Leviathan formula with estimated, not measured, α): plain drafts land around 0.96-1.54x. The 0.8B draft costs about 0.18-0.30 of the verifier per step, because the verifier reads only about 2 GB per token. Rolling back Gated DeltaNet state (about 30 SSM layers × about 2 MB, about 1.8 GB staged per γ=4 round) adds further cost.
  - It recommends hidden-state heads (MTP/EAGLE) or AMD's PARD-Qwen3-0.6B.
  — [zolotukhin.ai](https://zolotukhin.ai/blog/2026-04-28-why-speculative-decoding-does-not-net-out-on-qwen-35b-a3b/), [HackMD benchmark](https://hackmd.io/ODXuOQNzSiyUITz7g9mtBw)
- **Expert cache in mainline llama.cpp**:
  - `--moe-cache-mib N` arrived in PR #29887 (merged 2026-10-07), with multi-GPU support in #30112. It is an LRU GPU cache for experts stored in RAM. It is used only for batches of 32 tokens or fewer, so it helps decode and not long prefill. Misses are uploaded over PCIe. The author suggests a cache of about 10% of expert size and says about 75% hit rate or higher is needed.
  - RTX 5090: 30.8 → 67.8 t/s (2.2x, 89% hit rate).
  - **AMD R9700 (ROCm/HIP), `-cmoe`: 11.0 → 27.6 t/s with a 16,000 MiB cache.**
  - RTX 5060 Ti 16 GB: 1.29x.
  - RTX 3090 vs a tuned `--n-cpu-moe 44`: only 1-5%.
  - At hit rates of 43-58% it was slower than no cache, because PCIe became the bottleneck.
  - The source does not mention Vulkan support.
  — [developersdigest](https://www.developersdigest.tech/blog/llama-cpp-moe-offload-n-cpu-moe-vs-moe-cache-2026)
- **Research on MoE offloading** (different baselines, mostly datacenter or older models):
  - ProMoE (proactive expert prefetch): 1.83x prefill and 1.36x decode over a hand-tuned cache. Loading missing experts took over 60% of time at 50% caching. — [ProMoE](https://arxiv.org/html/2410.22134v1)
  - MoBiLE: 1.72x on a consumer GPU. — [search summary of arXiv 2510.12357](https://arxiv.org/pdf/2510.12357v1)
  - CPU-GPU collaborative inference with async miss handling. — [arXiv 2512.16473](https://arxiv.org/html/2512.16473)
  - MoE-Infinity targets personal machines. — [MoE-Infinity](https://arxiv.org/html/2401.14361v3)
  - No primary sources were retrieved for HOBBIT, Fiddler, or MoE-Lightning.
- **ik_llama.cpp**:
  - Community reports call it fastest for hybrid CPU+GPU on Qwen3 MoE, and its fused MoE path is claimed at about 1.9x. Both are claims, not controlled tests for this model. — [r/LocalLLaMA mirror](https://red.127.pp.ua/r/LocalLLaMA/comments/1keoint/llama_gotta_go_fast_both_ik_and_mainline_llamacpp), [llama.cpp issue #19480](https://github.com/ggml-org/llama.cpp/issues/19480)
  - Its hybrid path is built around CPU+CUDA. — [HF guide](https://huggingface.co/blog/Doctor-Shotgun/llamacpp-moe-offload-guide)
  - Inference: its GPU offload benefits may not carry over to ROCm/Vulkan, but its CPU-side kernels could still help the CPU expert half.
- **KTransformers**: ROCm support was added in March 2025. Its strongest kernels are AMX (Xeon) and Marlin (CUDA). No consumer-Radeon or AVX2 decode numbers were found. — [ktransformers fork README](https://github.com/lambda7xx/ktransformers)
- **Offload-split effect**: on the 9070 XT, Qwen3.6-35B-A3B went from 31.8 tg at `-ncmoe 40` to 39.0 tg at `-ncmoe 24` (ROCm). — [kr4ckhe4d](https://github.com/kr4ckhe4d/local-llm-benchmarks)

### Inferences
- A cheap, high-value experiment: a quant around 3-3.5 bpw (IQ3_XXS / Q3_K_S class, roughly 13-15 GB for 35B, estimated) could put the whole model or nearly all of it in VRAM. That moves decode from about 35-45 t/s toward the 120-150 t/s regime seen on R9700, at some quality cost. This probably beats any custom engine work.
- For Q4: hit rates should be high, since one user's routing concentrates on a subset of experts. But the expert cache competes with whole layers for the same 16 GB. The source's 1-5% result against a tuned `-ncmoe` warns that the gain may be small when most experts already sit in VRAM. PCIe 3.0 (about half of PCIe 4.0) makes misses twice as costly.
- Stacking MTP with offload: MTP verification batches γ+1 tokens, which touch the union of their experts. On the CPU-bound side this can cancel the gain. Benchmark it.

### Gaps
- No measured MTP or expert-cache numbers on a 9070 XT, on Vulkan, or on a PCIe 3.0 host.
- No EAGLE-3 head for Qwen 35B-A3B was found in llama.cpp.
- No primary numbers for HOBBIT, Fiddler, or MoE-Lightning, and no frequency-based (as opposed to LRU) hot-expert pinning in llama.cpp.

## Q3: Custom engines for single consumer GPUs: speedups and development cost

### Takeaway
The clearest example of a custom engine on RDNA4 is ZINC, a Zig + Vulkan engine with hand-tuned RDNA4 shaders. Months of focused work produced mixed results. It won on prefill but lost badly on decode against llama.cpp, so this evidence argues against a solo custom engine.

### Cited Findings
- ZINC: Zig engine with Vulkan (RDNA3/4), ROCm, and Metal backends. It has RDNA4-tuned wave64 / cooperative-matrix / fused shaders, MTP support, and an OpenAI API.
  - Its own May 2026 table for Qwen3 8B on the R9700: prefill 115.85 vs llama.cpp 84.73, but decode 60.52 vs 109.59 t/s.
  - A commenter reported 7.6 t/s against llama.cpp's 107 t/s. That is older and unverified.
  - It is labelled experimental. Continuous batching is still on the roadmap.
  — [search summary of ZINC sources](https://www.aipowerstacks.com/tools/zinc), [tproger](https://tproger.ru/news/zinc---inference-dvizhok-na-zig-dlya-zapuska-llm-na-potrebitelski)
- As of Oct 2026, ZINC's README says Linux 0.1.0 is out, model coverage and performance vary by backend, and its charts keep cases where llama.cpp is ahead. — [ZINC README mirror](https://hn.jakechampion.name/reader/https://github.com/zolotukhin/zinc)
- Mainline llama.cpp's MoE gains come from many contributors and keep arriving: op fusion (worth about 18.5% of MoE decode), Mesa/RADV releases (+48% MoE prefill), the expert cache, and MTP. — [#21043](https://github.com/ggml-org/llama.cpp/discussions/21043), [developersdigest](https://www.developersdigest.tech/blog/llama-cpp-moe-offload-n-cpu-moe-vs-moe-cache-2026)

### Inferences
- Even well-resourced custom efforts (ZINC; vLLM on gfx1201) trail llama.cpp Vulkan on batch-1 decode on RDNA4. Hybrid DeltaNet + MoE + MTP + GGUF quant support is a lot of surface area for one person to cover.

### Gaps
- No public data found on PowerInfer or fastllm with RDNA4/ROCm, or on a custom engine's development hours. ZINC's LOC and commit history were not retrieved.

## Q4: System-level tuning (power/clocks, ReBAR, hugepages, pinning, DDR4 OC, PCIe 3.0)

### Takeaway
With Q4 offload, decode speed tracks system RAM bandwidth, so DDR4 speed and CPU thread placement are the biggest system knobs. GPU power profiles and Vulkan queue settings each give single-digit to about 10% gains. PCIe 3.0 mostly hurts prefill and expert-cache misses.

### Cited Findings
- **Expert offload**: decode is RAM-bandwidth-bound, and decode traffic over PCIe is small activations. Large prefill batches copy CPU-held weights to the GPU, so prefill depends on PCIe. — [HF Doctor-Shotgun guide](https://huggingface.co/blog/Doctor-Shotgun/llamacpp-moe-offload-guide), [dev.to SomeOddCodeGuy](https://dev.to/someoddcodeguy/understanding-moe-offloading-5co6)
- **DDR4 vs DDR5**: moving from 5950X/DDR4-3200 to 9800X3D/DDR5 gave +23-37% on Qwen3.6 `-ncmoe` sweeps on the same 9070 XT. — [kr4ckhe4d](https://github.com/kr4ckhe4d/local-llm-benchmarks)
- **GPU power profile**: LACT with a 330 W cap and COMPUTE profile raised Qwen3.6-35B-A3B tg 102 → 110 (dual R9700). A `high` power profile lifted Qwen3-Next tg 88 → 100 but cut pp. — [#21043](https://github.com/ggml-org/llama.cpp/discussions/21043)
- **Vulkan knobs**:
  - `GGML_VK_ALLOW_GRAPHICS_QUEUE=1`: about +5% MoE decode, about -8% dense.
  - `-ub 2048 -b 16384`: about +29% MoE prefill.
  - Mesa 25.3+ / 26.x: large MoE gains.
  - Use a 1.4.x glslc.
  — [runaihome](https://runaihome.com/blog/rdna4-vulkan-vs-rocm-local-llm-benchmark-2026/), [#21043](https://github.com/ggml-org/llama.cpp/discussions/21043)
- **Kernel tuning on Strix Halo (APU)**: an AMD ROCm issue shows kernel params such as `amd_iommu=off`, `amd_pstate`, and a tuned profile helping. That was for an APU, so it may not carry over. — [ROCm/TheRock #2679](https://github.com/ROCm/TheRock/issues/2679)
- **PCIe 3.0**: no controlled PCIe 3.0 vs 4.0 MoE decode benchmark was found. Sources only say qualitatively that PCIe 3.0 slows expert uploads. — [developersdigest](https://www.developersdigest.tech/blog/llama-cpp-moe-offload-n-cpu-moe-vs-moe-cache-2026), [HF guide](https://huggingface.co/blog/Doctor-Shotgun/llamacpp-moe-offload-guide)

### Inferences
- These come from general knowledge and were not sourced in this research:
  - The i5-10600K has 6C/12T and PCIe 3.0 x16 (about 16 GB/s theoretical).
  - Overclocking DDR4 from 2666 to 3600 with tight timings could raise RAM bandwidth by about 30%. Since the CPU expert half dominates, decode could gain up to about 20-25%.
  - Use 6 threads (physical cores) for the CPU experts. `--no-mmap` / mlock and transparent hugepages may help a little.
  - Resizable BAR barely affects llama.cpp decode.

### Gaps
- No measured data on hugepages, thread pinning, or ReBAR effects for this workload. No DDR4 frequency scaling sweep for MoE offload.

## Q5: Bottom line: is a custom build realistic for one developer, and what's the payoff vs tuning llama.cpp?

### Takeaway
No. For this hardware the bottleneck is DDR4 and the 16 GB VRAM limit, not GPU kernel efficiency. Tuning existing tools is worth roughly 1.5-3x, if the user accepts a smaller quant. A custom engine might add about 10-20% on top, after months of work, with a high risk of ending up slower (as ZINC was on decode).

### Cited Findings
- Fully in VRAM, llama.cpp is at 56-61% of peak bandwidth on 35B-A3B MoE. — [#21043](https://github.com/ggml-org/llama.cpp/discussions/21043)
- Offloaded Q4 on the 9070 XT with DDR4: about 29-39 t/s tg, and offload-split tuning alone gave +23%. — [kr4ckhe4d](https://github.com/kr4ckhe4d/local-llm-benchmarks)
- The ZINC custom RDNA4 engine is behind llama.cpp on decode. — [aipowerstacks summary](https://www.aipowerstacks.com/tools/zinc)
- Existing features already cover the "advanced" ideas: MTP (merged May 2026) and the expert cache (merged Oct 2026, with an AMD 2.5x result in a pure `-cmoe` setup). — [unsloth](https://huggingface.co/unsloth/Qwen3.5-35B-A3B-MTP-GGUF), [developersdigest](https://www.developersdigest.tech/blog/llama-cpp-moe-offload-n-cpu-moe-vs-moe-cache-2026)

### Inferences
Effort/benefit ranking, estimated:
1. **A few hours of tuning, typically +20-50%:**
   - Pick a backend: ROCm 7.2 with rocWMMA FA for the offloaded case; Vulkan with Mesa 26.x if the model fits in VRAM.
   - Sweep `-ncmoe`, with `-ub 1024-2048`.
   - Run 6 CPU threads.
   - Set a COMPUTE power profile.
   - Use a recent build.
2. **Choose a quant that fits in VRAM, potentially about 2-3x decode:** IQ3/Q3-class, about 15 GB or less, so nearly everything sits in VRAM. Trades some quality.
3. **Try `--moe-cache-mib` against the best `-ncmoe` split, 0-2x depending on hit rate.** Expect less on PCIe 3.0. Verify Vulkan support or use ROCm.
4. **Enable `--spec-type draft-mtp`, +5-15% measured on MoE (claims up to 2x).** Hurts prefill. Interacts with offload.
5. **Overclock DDR4, up to about 20%** on the CPU-bound part. Hardware-dependent.
6. **Contribute targeted fixes upstream instead of a new engine, about 1-3% each but compounding:** RDNA4 shader tweaks such as `rm_kq` or removing redundant waits, or frequency-based expert pinning for `--moe-cache`.
7. **Full custom engine (HIP/Vulkan, DeltaNet + MoE + MTP + quant formats), months of work.** Upside is about 1.2-1.4x only in the all-in-VRAM case, and about 10% in the offloaded case. Realistic only as a learning project.

### Gaps
- No one has published a 9070 XT + PCIe 3.0 + DDR4 + Qwen 35B-A3B end-to-end tuned result combining an expert cache and MTP. The user should benchmark locally with `llama-bench`.
