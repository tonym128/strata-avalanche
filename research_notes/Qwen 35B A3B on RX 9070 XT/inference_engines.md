# Inference Engines for Qwen 35B-A3B MoE on RX 9070 XT (16 GB, RDNA4 gfx1201), Linux — as of Dec 2026

Context: hardware is an RX 9070 XT 16 GB, an i5-10600K (AVX2, no AVX-512), 64 GB DDR4 dual channel, running CachyOS. The user's "Qwen4 35B A3B" most likely means Qwen3.5-35B-A3B or its successor Qwen3.6-35B-A3B. Both appear widely in Dec 2026 sources; no "Qwen4 35B A3B" turned up. GGUF arch is `qwen35moe`: 40 blocks, 256 experts, 8 active per token ([llama.cpp issue #20598](https://github.com/ggml-org/llama.cpp/issues/20598)). One source describes it as a MoE/SSM ("Mamba") hybrid ([llama.cpp discussion #20881](https://github.com/ggml-org/llama.cpp/discussions/20881)).

## llama.cpp: Vulkan (RADV/AMDVLK) vs ROCm/HIP on gfx1201, plus key flags

### Takeaway
For this exact case (35B-A3B Q4_K_M, too big for 16 GB, experts partly offloaded to DDR4 with `-ncmoe`), the only same-machine, same-build data point is an RX 9070 XT with DDR4. There, ROCm/HIP (ROCm 7.2) clearly beats Vulkan: about 2x prompt processing at equal settings, and about +33% generation once tuned (about 1600 pp / 39 tg t/s vs 333 / 29). Vulkan (RADV) still tends to win when the model fits entirely in VRAM, which is the small-model and dense-small case. The honest answer is "benchmark both", but for hybrid CPU+GPU MoE the evidence leans ROCm.

### Cited Findings
**Single RX 9070 XT + DDR4 host (most relevant).** Source: llama.cpp `b10463` (`7c35571e5`), ROCm 7.2.53211, `llama-bench -fa 1`, from [kr4ckhe4d/local-llm-benchmarks](https://github.com/kr4ckhe4d/local-llm-benchmarks).
- Qwen3.6-35B-A3B Q4_K_M, `-ncmoe 40 -ub 512`: ROCm pp 706.0 t/s; Vulkan pp 333.4 / tg 29.3 t/s. The ROCm tg value was not recorded for that row.
- With ROCm tuned to `-ncmoe 24`: pp 1616–1654 t/s, tg 38.6–39.0 t/s. The author calls this 4.8x prompt speed and +33% generation over the Vulkan row. With `-ncmoe 40`: pp about 1200, tg about 31–32. At 131K depth with `-ncmoe 24`, tg is 22.2 t/s.
- Verified VRAM presets with Q8_0 KV and `-ub 1024 -b 2048 -fa on`:
  - 32K context: `-ncmoe 16`, 14.9 GB used.
  - 128K context: `-ncmoe 20`, 14.1 GB used.
  - 256K context: `-ncmoe 24`, 14.5 GB used.
  - `-ncmoe 12` failed to allocate even at minimal context, so 16 is the floor.
- Speed rises monotonically as more expert layers move to the GPU, i.e. as `-ncmoe` gets lower.
- Expert weights stream from DDR4 at about 40 GB/s, vs about 640 GB/s from VRAM. Larger ubatch amortizes expert transfers: Qwen3.6 gained about 188% going from `-ub 256` to `-ub 1024`.
- KV quant: q4_0 KV "costs up to 23% at depth". Moving a 64K preset from q4_0 to q8_0 raised tg from 24.4 to 29.1 t/s, so prefer q8_0 KV.
- Other MoE models on the same card, ROCm vs Vulkan:
  - Gemma4-26B-A4B `-ncmoe 8`: 1950/50.3 vs 1065/48.0.
  - Laguna 33B-A3B `-ncmoe 16`: 1244/55.3 vs 662/48.2.
- Small model fully in VRAM, GPT-OSS-20B shallow: Vulkan wins tg (180.8 vs 148.5). At 131K depth Vulkan collapses (22.3 vs 70.5 on ROCm, a "VRAM cliff").
- The author retired the Vulkan backend on 2026-08-17 in favor of ROCm.
- The same repo also reports Qwen3-Coder-30B-A3B (about 18 GB, spills past VRAM), as cited via search snippet: ROCm pp 274 / tg 30.6 vs Vulkan pp 529 / tg 22.6. That is an older or less tuned config, and it conflicts on pp with the tuned rows above. Source: [kr4ckhe4d](https://github.com/kr4ckhe4d/local-llm-benchmarks), via search snippet.

**Small dense model, fully in VRAM.** Llama 2 7B Q4_0 on RX 9070 XT, mid-2026, ROCm 7.2. Source: [runaihome](https://runaihome.com/blog/rdna4-vulkan-vs-rocm-local-llm-benchmark-2026/), updated Dec 5 2026.
- tg128: Vulkan 137.1 vs ROCm 101.3 t/s.
- pp512: 5036 vs 5055 t/s, i.e. a tie.
- Author's rule: Vulkan for MoE and 7–14B models, ROCm for dense 20B+.
- Caveat: these are community numbers mixed across builds.

**R9700 (same gfx1201 chip, 32 GB, model fully in VRAM).** Source: [llama.cpp discussion #21043](https://github.com/ggml-org/llama.cpp/discussions/21043), Mar–Aug 2026.
- Qwen3.5-35B-A3B on Vulkan: about 127 t/s stock, about 156 t/s tuned. Source: [runaihome summary](https://runaihome.com/blog/rdna4-vulkan-vs-rocm-local-llm-benchmark-2026/).
- `-ub 2048 -b 16384`: pp2048 +29% (2381 to 3074 t/s) on RADV, decode unchanged.
- Flash attention gives about +3% pp.
- `GGML_VK_ALLOW_GRAPHICS_QUEUE=1`: +4.7% decode on AMDVLK, no effect on RADV, hurts dense on AMDVLK by about 8%.
- `GGML_VK_DISABLE_FUSION` costs 18.5% decode. Never set it.
- `GGML_VK_DISABLE_MMVQ=1` gives about +0.8–2%.
- AMDVLK dense prefill is about 4x slower than RADV (207 vs 823 t/s on 27B). Prefer RADV.
- Mesa 25.3+ brought large MoE prefill gains, about +48% in one custom build. Mesa 26.0.x/26.1 were used later.
- KV q8_0/q4_0 cost only about 0.3–0.5% decode on a fully-in-VRAM setup.
- Set `VK_ICD_FILENAMES` explicitly when multiple ICDs are installed.
- Vulkan pp for MoE was "consistently best" in the early tests. One tester later found ROCm faster for dense models over about 20B.

**Build flags.** Source: [runaihome](https://runaihome.com/blog/rdna4-vulkan-vs-rocm-local-llm-benchmark-2026/).
- Vulkan: `-DGGML_VULKAN=ON`.
- ROCm: `-DGGML_HIP=ON -DGPU_TARGETS=gfx1201 -DGGML_HIP_ROCWMMA_FATTN=ON`. rocWMMA FA on RDNA4 needs ROCm 7+.
- `HSA_OVERRIDE_GFX_VERSION` is unnecessary on gfx1201 and may hurt.
- `-DGGML_ROCM` and Kompute are obsolete.

**Phoronix (2026).** The Vulkan back-end was "still delivering consistently better performance than ROCm" in their Lemonade tests, but ROCm was fastest on Qwen3-14B in an Oct 2026 Lemonade comparison. Sources: [Phoronix p2](https://www.phoronix.com/review/lemonade-vulkan-rocm/2), [p3](https://www.phoronix.com/review/lemonade-vulkan-rocm/3), via search snippets only (the page returned 403 to fetch).

### Inferences
- Qwen3.5/3.6-35B-A3B Q4_K_M is about 20+ GB, so on 16 GB it must use `--n-cpu-moe`/`-ncmoe` (or `-ot ".ffn_.*_exps.=CPU"`). In that hybrid regime ROCm's advantage is large on this exact hardware class. A starting point:

  ```
  -ngl 99 -ncmoe 20..24 -fa on -ub 1024 -b 2048 -ctk q8_0 -ctv q8_0
  ```

  Then lower `-ncmoe` until VRAM is nearly full.
- Using a smaller quant (IQ3_XXS/Q3) so the whole model fits in 16 GB would likely flip the preference back to Vulkan RADV and give much higher tg. A 16 GB RTX 5060 Ti ran Qwen3.5-35B-A3B IQ3_XXS fully on GPU at 47–51 t/s with 160K context ([njannasch.dev](https://njannasch.dev/blog/running-qwen-3-5-35b-a3b-on-5060-ti/)).
- `--threads`: with a 6-core CPU, use the physical core count (6) for the CPU expert work. This is common practice and was not verified in a source for this hardware.

### Gaps
- No source directly compared `-ot` vs `-ncmoe`, mmap vs mlock, or thread counts on this CPU.
- There is no ROCm tg number at `-ncmoe 40` in the head-to-head row.
- I found no RX 9070 XT AMDVLK vs RADV MoE comparison. AMDVLK has reportedly been discontinued by AMD in favor of RADV, but I did not verify that in this session.

## ik_llama.cpp on AMD

### Takeaway
ik_llama.cpp is CUDA/CPU-focused. Its Vulkan backend works but is "limited" and historically slower than mainline Vulkan, and ROCm/HIP builds are not supported or maintained. It does now load Qwen3.5-35B-A3B. On an AMD GPU it is not a recommended path. Its CPU-side MoE gains would apply only to the expert portion.

### Cited Findings
- From ubergarm, Jun 28 2025 (old): Vulkan and ROCm/HIP "not the focus of this fork". Vulkan compiles with limited inference. HIP would not compile for gfx1100. Mainline Vulkan was faster and used less memory on a 7900 XTX. Source: [ik_llama.cpp discussion #562](https://github.com/ikawrakow/ik_llama.cpp/discussions/562).
- From ikawrakow, Jul 6 2025: Vulkan is usable after PR #584 but "far behind CUDA, especially for MoE". He is not motivated to pursue it without user interest. Source: [discussion #562](https://github.com/ikawrakow/ik_llama.cpp/discussions/562).
- Qwen3.5-35B-A3B pre-fused quants initially failed in ik_llama.cpp; an update says "it works now, ik added support". The thread is undated. Source: [HF AesSedai discussion #6](https://huggingface.co/AesSedai/Qwen3.5-35B-A3B-GGUF/discussions/6).

### Inferences
- In principle you could run the CPU experts in ik_llama.cpp with Vulkan for attention. Given the 2025 findings and the lack of 2026 AMD results, expect it to be slower than mainline ROCm.

### Gaps
- I found no 2026 status for ik_llama.cpp Vulkan/HIP and no RDNA4 benchmarks.

## ROCm support for gfx1201 and PyTorch

### Takeaway
gfx1201 (RX 9070 XT) is officially supported. Production support arrived in the ROCm 7.x line (7.2.x lists it as fully supported). The latest release is ROCm Core SDK 10.2.0 (2026-11-18), which still lists the RX 9070 XT and ships PyTorch 2.15.0. ROCm 6.4 only had partial or early RDNA4 support, and pre-7 builds lacked WMMA FA for RDNA4. Officially supported distros are Ubuntu and RHEL, not Arch/CachyOS, though CachyOS users run it (see vLLM section).

### Cited Findings
- ROCm 7.2.3 system requirements list RX 9070 XT/9070 GRE/9070 = gfx1201 as "Supported". Source: [ROCm 7.2.3 docs](https://rocm.docs.amd.com/projects/install-on-linux/en/docs-7.2.3/reference/system-requirements.html).
- The ROCm 7.11 preview (TheRock stream) added RX 9070 family GPUs. Since ROCm 7.14, ROCm uses TheRock as its build system. Sources: [7.11 notes](https://rocm.docs.amd.com/en/7.11.0-preview/about/release-notes.html), [10.2.0 notes](https://rocm.docs.amd.com/en/docs-10.2.0/about/release-notes.html).
- ROCm Core SDK 10.2.0 (2026-11-18) lists gfx1201 (RX 9070 XT, R9700, etc.), Linux on Ubuntu 26.04.1/24.04.5/22.04.5 and RHEL 10.3/9.9, and PyTorch 2.15.0 for Python 3.11–3.14. The notes do not explain the jump from 7.x to 10.x. Source: [ROCm 10.2.0 release notes](https://rocm.docs.amd.com/en/docs-10.2.0/about/release-notes.html).
- ROCm 7.2 (Jan 2026) natively supports gfx1201. Source: [runaihome](https://runaihome.com/blog/rdna4-vulkan-vs-rocm-local-llm-benchmark-2026/).
- At R9700 launch, Ollama's bundled ROCm 6.x lacked gfx1201 kernels ("total vram = 0 B", silent CPU fallback; Ollama #13236). Source: [runaihome](https://runaihome.com/blog/rdna4-vulkan-vs-rocm-local-llm-benchmark-2026/).

### Inferences
- The benchmarks above used ROCm 7.2. ROCm 10.x should work but is untested in these sources (runaihome did not re-run on 10.2.0). On CachyOS, the Arch repo ROCm packages or TheRock nightlies are the practical routes.

### Gaps
- No 10.x llama.cpp benchmark on gfx1201.
- CachyOS-specific ROCm packaging status was not verified.

## vLLM and SGLang on RDNA4 consumer GPUs

### Takeaway
vLLM runs on gfx1201 (ROCm 7.2–7.14, vLLM 0.20–0.23) but has several drawbacks:
- FP8 kernels for RDNA4 need community patches.
- Tuned configs are lacking.
- Version regressions are common.
- On a 16 GB card it is a non-starter for a 35B model: about 35 GB in FP8, about 18–20 GB in 4-bit AWQ/GPTQ, plus KV.
- vLLM's CPU offload is slow, unlike llama.cpp's expert offload.

Even on a 9B model that fits, llama.cpp Vulkan beat vLLM ROCm on a 9070 XT under CachyOS.

### Cited Findings
- RX 9070 XT on CachyOS, ROCm 7.2.0, Mesa-git RADV: llama-server Vulkan 62 t/s (Qwen3.5-9B Q6_K_XL) vs vLLM 48 t/s (Qwen3.5-9B-FP8). gfx1201 is missing from vLLM's platform detection, so the optimized FP8 Triton path is not used. The workaround is to patch `vllm/platforms/rocm.py` `on_mi3xx()` and add RDNA4 FP8 configs, tracked in vllm#28649. Source: [ivangotoy/llama-server-rdna4-vulkan](https://github.com/ivangotoy/llama-server-rdna4-vulkan).
- PR #36659, "[ROCm] Enable FP8 inference on gfx1201 … with aiter kernels", is still a draft. A May 2026 vLLM forum answer claims RDNA4 FP8 works "with the necessary kernel/config patches"; that answer may be bot-generated and is weak evidence. Sources: [vllm PR #36659](https://github.com/vllm-project/vllm/pull/36659), [discuss.vllm.ai](https://discuss.vllm.ai/t/rdna4-fp8-support/2610).
- Aug 2026, 4x R9700, moving from vLLM 0.20.2 to 0.23.x and ROCm 7.2.1 to 7.14:
  - Qwen3.6-35B-A3B-FP8 regressed about 48% (77 to 39 t/s at concurrency 1). Gemma unchanged.
  - No tuned Triton configs exist for R9700. `aiter` is absent, and `VLLM_ROCM_USE_AITER=1` does nothing or crashes.
  - Advice: do not upgrade for FP8 MoE.
  
  Source: [Level1Techs](https://forum.level1techs.com/t/vllm-0-23-x-rocm-7-14-upgrade-on-4x-radeon-ai-pro-r9700-50-regression-on-one-model-unaffected-on-another-but-a-free-9-via-kernel-tuning/253460).
- vLLM support for RDNA4 required patching in v0.20.0. Source: search snippet summarizing [openclawdc](https://openclawdc.com/blog/rx-9070-xt-local-llm/) / [localaimaster](https://localaimaster.com/blog/amd-rocm-local-llm-setup) (secondary).

### Inferences
- A 35B MoE in vLLM needs 32 GB or more (R9700-class) or multiple GPUs. On a single 16 GB 9070 XT it does not fit at FP8 or 4-bit with useful context. Skip vLLM and SGLang for this use case.

### Gaps
- I found no SGLang-on-RDNA4 sources (SGLang's ROCm focus is Instinct).
- vLLM's `--cpu-offload-gb` performance for MoE on RDNA4 is not documented.

## Other options (Ollama, LM Studio, Lemonade, KTransformers, MLC-LLM, ExLlamaV3, koboldcpp, llama-swap, TabbyAPI)

### Takeaway
Ollama, LM Studio, Lemonade, koboldcpp and llama-swap are all llama.cpp-based or front llama.cpp, so none should beat a tuned upstream llama.cpp build. They often lag upstream and give less control over `-ncmoe`/`-ot`. ExLlamaV3 (and so TabbyAPI with EXL3) has no ROCm support. I found no evidence of KTransformers running on AMD consumer GPUs. MLC-LLM is unresearched here.

### Cited Findings
- Ollama:
  - Vulkan via `OLLAMA_VULKAN=1`, set in the systemd unit. Experimental in v0.12.6, shipped in binaries from v0.12.11.
  - Early ROCm 6.x bundles lacked gfx1201 kernels (#13236).
  
  Source: [runaihome](https://runaihome.com/blog/rdna4-vulkan-vs-rocm-local-llm-benchmark-2026/).
- Lemonade (AMD):
  - Ships its own llama.cpp ROCm and Vulkan builds ([lemonade-sdk/llamacpp-rocm](https://github.com/lemonade-sdk/llamacpp-rocm), [llama.cpp-builds](https://github.com/lemonade-sdk/llama.cpp-builds)).
  - Select the backend with `lemonade run <MODEL> --llamacpp rocm` ([AMD playbook](https://developer.amd.com/playbooks/lemonade-getting-started)).
  - Lemonade 11.9 added an HRX-runtime llama.cpp backend, initially for RDNA3 and Strix Halo only, not RDNA4 ([Phoronix](https://www.phoronix.com/news/Lemonade-11.9-ROCm-HRx)).
  - R9700 testers used Lemonade's ROCm llama.cpp build as a convenient bundled option ([discussion #21043](https://github.com/ggml-org/llama.cpp/discussions/21043)).
- LM Studio distributes Qwen3.5-35B-A3B (arch `qwen35moe`) ([LM Studio](https://www.lmstudio.ai/qwen/qwen3.5-35b-a3b)). Its llama.cpp-based runtime is well known but was not verified in this session.
- ExLlamaV3: README says "Currently on the to-do list: ROCm support" ([exllamav3](https://github.com/turboderp-org/exllamav3)).
- KTransformers: no results on AMD GPU support (search returned nothing).

### Inferences
- For the fastest result, build llama.cpp upstream yourself with HIP for gfx1201 (with rocWMMA FA), and optionally a Vulkan build to A/B. Put llama-swap or a plain llama-server in front. Use Lemonade's prebuilt ROCm binaries if you want to avoid a ROCm toolchain build.

### Gaps
- MLC-LLM, koboldcpp, TabbyAPI and llama-swap status were not researched with sources this session. Their wrapper status (koboldcpp and llama-swap use or front llama.cpp; TabbyAPI uses ExLlama) is from background knowledge.
- No KTransformers AMD evidence.

## Known bugs and regressions on RDNA4

### Takeaway
Several issues matter for this model: missing gfx1201 kernels for the new SSM/hybrid ops in some prebuilt ROCm binaries (segfault on Qwen3.5-35B-A3B), a past hybrid-model prefill regression in llama.cpp, Vulkan's VRAM/deep-context cliff, the glslc shader-compiler regression, and vLLM FP8 problems.

### Cited Findings
- Qwen3.5-35B-A3B segfaults on an R9700 (gfx1201) with ROCm. The suggested cause is a prebuilt binary without gfx1201 kernels, or newest SSM kernels lacking gfx1201 codepaths. This is one user's diagnosis. Source: [llama.cpp discussion #20881](https://github.com/ggml-org/llama.cpp/discussions/20881), via search snippet.
- A llama.cpp build from Jul 6 2026 dropped hybrid-model prefill to 17 t/s (vs 799 on b10107). Later builds fixed it. Source: [discussion #21043](https://github.com/ggml-org/llama.cpp/discussions/21043).
- glslc 2023.8 caused a severe Vulkan regression, fixed with LunarG SDK 1.4.357.1 (Aug 2026). Source: [discussion #21043](https://github.com/ggml-org/llama.cpp/discussions/21043).
- A possible kernel 6.19 RADV decode regression of about 10% (unbisected). Source: [discussion #21043](https://github.com/ggml-org/llama.cpp/discussions/21043).
- An MCLK stuck issue on kernel 6.17. Source: [discussion #21043](https://github.com/ggml-org/llama.cpp/discussions/21043).
- The `-ub` 65–256 "dead band" turned out to be a 256 MB BAR issue on an eGPU, not RDNA4. Make sure ReBAR is on. Source: [discussion #21043](https://github.com/ggml-org/llama.cpp/discussions/21043).
- Vulkan deep-context collapse: GPT-OSS-20B dropped to 22.3 t/s at 131K vs 70.5 on ROCm. Source: [kr4ckhe4d](https://github.com/kr4ckhe4d/local-llm-benchmarks).
- llama.cpp `peg-native` tool-call parser bug with Qwen3-Coder-Next, fixed in commit `153d324bc`. Source: [kr4ckhe4d](https://github.com/kr4ckhe4d/local-llm-benchmarks).
- vLLM: gfx1201 FP8 not detected (#28649). The 0.23/ROCm 7.14 FP8 MoE regression was about 48%. Sources: [ivangotoy](https://github.com/ivangotoy/llama-server-rdna4-vulkan), [Level1Techs](https://forum.level1techs.com/t/vllm-0-23-x-rocm-7-14-upgrade-on-4x-radeon-ai-pro-r9700-50-regression-on-one-model-unaffected-on-another-but-a-free-9-via-kernel-tuning/253460).

### Inferences
- Build HIP yourself with `-DGPU_TARGETS=gfx1201` (don't rely on generic prebuilt ROCm binaries) and use a recent llama.cpp build (post-Jul 2026). Both are important for the Qwen3.5/3.6 hybrid architecture.

### Gaps
- I could not confirm whether the gfx1201 SSM-kernel segfault is fixed upstream as of Dec 2026.
