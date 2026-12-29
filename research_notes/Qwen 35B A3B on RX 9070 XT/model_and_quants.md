# Qwen4-35B-A3B: Model Identity, Architecture, Quantized Variants, and Fit on 16 GB VRAM + 64 GB RAM

Research date: 2026-12-09. The model came out about six days earlier, so most numbers come from launch-week vendor docs, guides and single-user reports. Treat speed numbers as indicative.

## Q1: Does "Qwen4 35B A3B" exist, and which model is it?

### Takeaway
Yes. Qwen4-35B-A3B is a real model and the first open-weight model in the Qwen4 family. It was released on about 2026-12-03/04 under Apache 2.0 on Hugging Face (`Qwen/Qwen4-35B-A3B`) and ModelScope. It is a different model from the older Qwen3.5-35B-A3B and Qwen3.6-35B-A3B, which share the "35B-A3B" name.

### Cited Findings
- Qwen4-35B-A3B is the first open-weight Qwen4 model. Weights are on HF and ModelScope under Apache 2.0, and it takes text, image and video input with a native 1M context — [MarkTechPost, 2026-12-04](https://www.marktechpost.com/2026/12/04/alibaba-qwen4-35b-a3b-open-weight-moe-1m-context/); [The New Stack](https://thenewstack.io/alibaba-qwen4-open-weights/); [LetsDataScience](https://letsdatascience.com/news/alibaba-qwen-releases-open-weight-qwen4-35b-a3b-under-apache-dfa38350)
- Release date listed as 2026-12-03 — [Raschka LLM Architecture Gallery](https://sebastianraschka.com/llm-architecture-gallery/models/qwen4-35b-a3b.md)
- The official model card is image-text-to-text ("Causal Language Model with Vision Encoder"). Its citation says December 2026, and it has an MTP update note dated 2026/12/07 — [HF Qwen/Qwen4-35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B)
- Alibaba says 3B parameters are active per token. One report says HF lists about 3.8B — [MarkTechPost](https://www.marktechpost.com/2026/12/04/alibaba-qwen4-35b-a3b-open-weight-moe-1m-context/)
- Benchmarks are self-reported: DeepSWE v1.1 61.8 vs Qwen3.8-Flash-Next 58.7. Artificial Analysis Intelligence Index is 25. The model is token-hungry, averaging about 205k output tokens per task, about 160k of them reasoning — [MarkTechPost](https://www.marktechpost.com/2026/12/04/alibaba-qwen4-35b-a3b-open-weight-moe-1m-context/)
- Older models with similar names: Qwen3.5-35B-A3B is a hybrid Gated DeltaNet + Gated Attention MoE VLM with 262k native context, served by Alibaba as "Qwen3.5-Flash" — [unsloth Qwen3.5 GGUF](https://huggingface.co/unsloth/Qwen3.5-35B-A3B-GGUF); [Alibaba Cloud Model Studio](https://help.aliyun.com/en/model-studio/qwen3-5-35b-a3b). There is also a Qwen3.6-35B-A3B — [NYU Shanghai RITS](https://rits.shanghai.nyu.edu/ai/qwen3-6-35b-a3b-alibaba-open-sources-a-frontier-class-agentic-coder/)
- Independent review headline: "Qwen4 is finally open: slower than Qwen3.6, better on my coding test" — [Towards AI](https://pub.towardsai.net/qwen4-is-finally-open-slower-than-qwen3-6-better-on-my-coding-test-4d6bba1d3fc2)

### Inferences
- If the user typed "Qwen4 35B A3B" in December 2026, they almost certainly mean Qwen4-35B-A3B and not a typo for Qwen3.5 or 3.6. If they downloaded files before 2026-12-03, those files are Qwen3.5 or 3.6.

### Gaps
- I did not verify release dates for Qwen3.5-35B-A3B and Qwen3.6-35B-A3B. They are not needed if the target is Qwen4.

## Q2: Architecture details that affect inference speed

### Takeaway
Qwen4-35B-A3B is a 40-layer hybrid MoE. It has 30 Gated DeltaNet (linear attention) layers and 10 "Qwen Sparse Attention" (QSA) layers, 256 experts with 8 routed + 1 shared active per token, hidden size 2048, and 1M native context. It also has a 1-layer MTP head and a vision encoder. Two things differ from Qwen3.5/3.6. First, there is a huge 20B-parameter n-gram embedding table (also called "Engram" or PLE), so the file holds about 57B parameters even though the model is "35B". Second, QSA layers use a lightning-indexer top-k sparse attention.

### Cited Findings
- 35B main params, 3B activated, plus 20B n-gram embedding and 2B MTP. HF lists 57B params in total — [HF model card](https://huggingface.co/Qwen/Qwen4-35B-A3B)
- 40 layers in the layout 10 × (3 × (Gated DeltaNet → MoE) → 1 × (QSA → MoE)). Hidden dim is 2048 — [HF model card](https://huggingface.co/Qwen/Qwen4-35B-A3B)
- Gated DeltaNet: 32 V heads, 16 QK heads, head dim 128 — [HF model card](https://huggingface.co/Qwen/Qwen4-35B-A3B)
- QSA: 16 Q heads, 2 KV heads, head dim 256, RoPE dim 64. The indexer is MQA with 4 query heads and 1 key head (head dim 128). The budget is 512 blocks or 2048 tokens — [HF model card](https://huggingface.co/Qwen/Qwen4-35B-A3B)
- MoE: 256 experts, 8 routed + 1 shared active, expert intermediate dim 512 — [HF model card](https://huggingface.co/Qwen/Qwen4-35B-A3B); also [Raschka](https://sebastianraschka.com/llm-architecture-gallery/models/qwen4-35b-a3b.md)
- Gated residual ("hyper-connection" style) with 4 branches, bottleneck rank 256 — [HF model card](https://huggingface.co/Qwen/Qwen4-35B-A3B)
- Vocabulary 248,320 (padded). The n-gram embedding has 10,000,000 entries (bigrams/trigrams) injected at layer 2 — [HF model card](https://huggingface.co/Qwen/Qwen4-35B-A3B)
- Each token reads only 16 rows of the n-gram table, so the table does not need to be in VRAM — [freakyjolly guide](https://freakyjolly.com/qwen4-35b-a3b-16gb-gpu/)
- MTP: 1 layer, trained with multi-step — [HF model card](https://huggingface.co/Qwen/Qwen4-35B-A3B)
- Context is 1,048,576 tokens native — [HF model card](https://huggingface.co/Qwen/Qwen4-35B-A3B)
- The vision encoder's specs are not given on the card — [HF model card](https://huggingface.co/Qwen/Qwen4-35B-A3B)
- Recommended serving: SGLang, vLLM or TokenSpeed for production; llama.cpp, Ollama, Unsloth, mlx-vlm, LiteRT-LM or Docker Model Runner locally — [HF model card](https://huggingface.co/Qwen/Qwen4-35B-A3B)
- Recommended sampling: thinking mode uses temp 1.0, top_p 0.95, top_k 20. Non-thinking mode uses temp 0.7, top_p 0.8, top_k 20, presence_penalty 1.5. Reasoning effort levels are xhigh, high (default), low and off — [unsloth GGUF card](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF)

### Inferences
- Per-token compute is small: about 3B active, of which the experts are 9 × 512-wide FFNs per layer. Decode speed is therefore limited by memory bandwidth for the active experts. When experts sit in DDR4, PCIe transfers or CPU memory bandwidth become the bottleneck. That explains why llama.cpp's GPU expert cache (`--moe-cache-mib`) roughly doubles decode speed on 16 GB cards.
- Rough estimate: of the roughly 37B non-n-gram params, nearly all are expert weights. At Q4 (about 4.5–5 bits/weight) that is about 20–22 GB without the n-gram table. This is consistent with the 21.9 GB VRAM measured for Q4_K_M at 32k on a 4090 (see Q4). So Q4 does not fit in 16 GB without expert offload.

### Gaps
- No public specs for the vision encoder, such as parameter count or mmproj size.
- No exact count of non-expert vs expert parameters.

## Q3: Engine support (llama.cpp / GGUF and others)

### Takeaway
Mainline llama.cpp supports Qwen4 from PR #33626, merged 2026-12-03. Qwen4 maps onto the existing `qwen4exp` graph that was first built for Qwen3.8-Flash-Next. That graph includes the QSA lightning indexer (with Vulkan tiling work), lazy or SSD-backed loading of the n-gram table, MTP speculative decoding (`--spec-type draft-mtp`), mmproj vision, and a MoE expert GPU cache. Day-0 support also covered transformers, vLLM, SGLang and MLX. Caveats: MLX quants are text-only with no MTP. I found no confirmation that the QSA sparse path has been checked on ROCm/HIP or Vulkan on RDNA4. Builds or packages older than the PR fail with "unknown pre-tokenizer type qwen4".

### Cited Findings
- PR #33626 "model: qwen4" was merged on 2026-12-03 by ngxson (commit 74e7f44) and matches transformers PR #51678. The PR body does not list backend support or limitations — [llama.cpp PR #33626](https://github.com/ggml-org/llama.cpp/pull/33626)
- An Unsloth PR description says llama.cpp maps `Qwen4Moe*` onto its existing qwen4exp graph — [llama.cpp PR #33626 (cross-links)](https://github.com/ggml-org/llama.cpp/pull/33626)
- Unsloth says Qwen4 needs mainline llama.cpp from PR #33626 onward, so build from latest master — [Unsloth Qwen4 docs](https://unsloth.ai/docs/models/qwen4)
- The llama.cpp "releases/latest" (v1.1.0) predates Qwen4 support. A tester used build b12973 — [computingforgeeks](https://computingforgeeks.com/run-qwen4-35b-a3b-locally/)
- Downstream breakage: Docker Model Runner reported "unknown pre-tokenizer type qwen4", and llama-cpp-python was pinned below a version that supports Qwen4 — [PR #33626 linked issues](https://github.com/ggml-org/llama.cpp/pull/33626)
- Day-0 support in transformers, llama.cpp, vLLM, SGLang and MLX — [MarkTechPost](https://www.marktechpost.com/2026/12/04/alibaba-qwen4-35b-a3b-open-weight-moe-1m-context/)
- qwen4exp history in llama.cpp:
  - The early support commit said the QSA indexer and the PLE n-gram embedding were not wired up yet and would land later.
  - Later commits added a `ggml_lightning_indexer` op, tiled it for Vulkan, and moved the indexer K cache into `llama_memory_hybrid_idx`.
  - A bug fix makes memory reservation use the sparse graph instead of the dense fallback. It was tested on CUDA.

  Sources: [llama.cpp commit 1caf6c57](https://app.semanticdiff.com/gh/ggml-org/llama.cpp/commit/1caf6c5711ee3204b223f2e6197b8336eb6ef331); [commit 035e2273](https://app.semanticdiff.com/gh/ggml-org/llama.cpp/commit/035e22731a7fd70b9854b3a2d64ec68e9b1a45d3); summarized via search, not read in full
- The BeeLlama fork v0.4.5 inherits QSA sparse attention, PLE n-gram embeddings and native Vulkan FlashAttention for quantized K/V. It builds Vulkan and ROCm 7.2 targets — [BeeLlama v0.4.5](https://newreleases.io/project/github/Anbeeld/beellama.cpp/release/v0.4.5)
- A third-party report says Qwen4-35B-A3B Vulkan prefill is 10–16% slower on an RX 7900 XTX in a fork — [PR #33626 cross-link to Anbeeld/beellama.cpp#218](https://github.com/ggml-org/llama.cpp/pull/33626)
- Key llama.cpp flags for Qwen4:
  - n-gram table: `--lazy-mode on` / `-lzm` (default `auto`), `--load-mode mmap|none`, `-ot per_layer_token_embd=CPU`, `--ple <file>` to swap the engram table.
  - MoE offload: `--n-cpu-moe N` and `--moe-cache-mib N`.
  - MTP: `--spec-type draft-mtp --spec-draft-n-max N`.
  - Vision: `--mmproj`.

  Sources: [Unsloth docs](https://unsloth.ai/docs/models/qwen4); [computingforgeeks](https://computingforgeeks.com/run-qwen4-35b-a3b-locally/)
- MTP is built into every Unsloth GGUF, so no `-md` is needed. ggml-org files need a separate MTP sidecar, which exists only for BF16, Q4_K_M and Q8_0. A Q6_K main file failed with "model doesn't contain MTP layers" — [Unsloth docs](https://unsloth.ai/docs/models/qwen4); [computingforgeeks](https://computingforgeeks.com/run-qwen4-35b-a3b-locally/)
- One user found that a separate MTP file drafts about 30% faster than the built-in head when experts are on CPU (`--cpu-moe`), on a 16 GB Pascal card — [llama.cpp Discussion #33910](https://github.com/ggml-org/llama.cpp/discussions/33910)
- MLX quant is text-only, with no vision encoder and no MTP head — [Unsloth docs](https://unsloth.ai/docs/models/qwen4)
- Vision works in Ollama. The vLLM recipe on 24 GB cards had to disable the image and video encoders. llama.cpp vision was not tested in that article — [computingforgeeks](https://computingforgeeks.com/run-qwen4-35b-a3b-locally/). Unsloth ships mmproj-BF16, mmproj-F16 and mmproj-F32 — [Unsloth docs](https://unsloth.ai/docs/models/qwen4)
- AMD's Day-0 support targets Instinct MI350 with ROCm vLLM. vLLM has a ROCm QSA implementation in Triton — [AMD Instinct article](https://amd.com/en/developer/resources/technical-articles/2026/day-0-support-for-qwen-4-0-on-amd-instinct-gpus.html); [vLLM docs qwen4_exp/amd/qsa](https://docs.vllm.ai/en/latest/api/vllm/models/qwen4_exp/amd/qsa/)
- An AMD consumer blog titled "Run Qwen4 35B A3B on AMD Ryzen AI Max and Radeon GPUs" exists, but the page timed out — [AMD blog](https://www.amd.com/en/blogs/2026/run-qwen4-35b-a3b-on-amd-ryzen-ai-max-agentic-and-pcs-radeon-gpus.html)
- The 9070 XT (gfx1201) is detected natively by llama.cpp HIP and Vulkan (KHR_coopmat). Phoronix found that the Vulkan backend still often beats ROCm in 2026 — [search summary of llama.cpp issues / Phoronix](https://www.phoronix.com/review/lemonade-vulkan-rocm/3); RDNA4 tuning thread: [llama.cpp Discussion #21043](https://github.com/ggml-org/llama.cpp/discussions/21043)

### Inferences
- On an RX 9070 XT, use a llama.cpp master build at or after 2026-12-03, with Vulkan or HIP (gfx1201). Distro packages built before that date will not load the model. Vulkan is the safer default given the RDNA history. Whether QSA's lightning indexer has optimized HIP kernels is unverified, so A/B testing both backends is warranted.
- vLLM on RDNA4 consumer cards is reported as immature, so it is not a realistic option for a 16 GB card.

### Gaps
- No confirmed list of which backends (HIP vs Vulkan) implement `ggml_lightning_indexer` and Gated DeltaNet ops natively, versus falling back to CPU.
- No Qwen4 benchmark on an RX 9070 XT or any RDNA4 card found.

## Q4: Available quantizations, sizes, and fit on 16 GB VRAM + 64 GB RAM

### Takeaway
GGUF file sizes include the 11–22 GB n-gram table, which never needs to be in VRAM. Use `--lazy-mode on` / `-ot per_layer_token_embd=CPU`. With 64 GB RAM you can also hold it in RAM, which avoids NVMe re-reads.

What does need VRAM is roughly the file size minus the table. For Q4 that is about 20–22 GB, so on 16 GB:
- Only about 2–3-bit quants (UD-IQ2_M to UD-Q3_K_XL) come close to running fully on GPU.
- Every 4-bit and larger quant needs `--n-cpu-moe` expert offload. Pair it with `--moe-cache-mib` (about 1.5–2 GB).

With 64 GB RAM, everything up to Q6_K or even Q8_0 fits in VRAM + RAM. The trade-off is decode speed, not feasibility.

### Cited Findings
- Unsloth GGUF (UD dynamic) file sizes in GB. The MTP head is built into every quant:

  | Bits | Quants and sizes (GB) |
  |---|---|
  | 1-bit | UD-IQ1_S 21.3, UD-IQ1_M 22.3 |
  | 2-bit | UD-IQ2_XXS 23.4, UD-IQ2_XS 24.5, UD-IQ2_S 25.5, UD-IQ2_M 26.6, UD-Q2_K_XL 27.7 |
  | 3-bit | UD-IQ3_XXS 28.7, UD-IQ3_S 29.8, UD-Q3_K_XL 30.9 |
  | 4-bit | UD-IQ4_XS 32.0, UD-IQ4_NL 33.1, UD-Q4_K_S 34.2, UD-Q4_K_M 35.2, UD-Q4_K_XL 36.2 |
  | 5-bit | UD-Q5_K_S 41.3, UD-Q5_K_M 42.4, UD-Q5_K_XL 43.2 |
  | 6-bit | UD-Q6_K 50.9, UD-Q6_K_XL 52.2 |
  | 8-bit | Q8_0 60.0, UD-Q8_K_XL 62.3 |
  | 16-bit | BF16 113 |
  | MTP sidecars | Q6_K 1.8, Q8_0 2.01, BF16 3.76 |

  Source: [unsloth/Qwen4-35B-A3B-GGUF](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF)
- The embedded MTP head precision scales with quant: Q4_K (0.49 GB) for ≤UD-Q3_K_XL, Q5_K (0.59 GB) for UD-IQ4/Q4, Q6_K (0.71 GB) for Q5, Q8_0 (0.92 GB) for Q6, and BF16 (1.72 GB) for UD-Q8_K_XL — [Unsloth docs](https://unsloth.ai/docs/models/qwen4)
- Engram (n-gram) table sizes when swapped separately: BF16 40.96 GB, Q8_0 21.76 GB, Q5_1 15.36 GB, IQ4_NL 11.52 GB. Relative RMSE vs BF16 is 0, 0.0053, 0.0377 and 0.0758 — [Unsloth docs](https://unsloth.ai/docs/models/qwen4)
- Measured n-gram table share of files: Q4_K_M has a 36.0 GB file with a 14.1 GB table. Q6_K has a 51.0 GB file with a 21.8 GB table. Q8_0 has a 59.4 GB file with a 21.8 GB table — [computingforgeeks](https://computingforgeeks.com/run-qwen4-35b-a3b-locally/)
- The ggml-org (llama.cpp team) Q4_K_M GGUF is reported at 30.64 GiB (about 32.9 GB). That conflicts with the 36.0 GB file in the computingforgeeks table. The ggml-org repo was later renamed with an "-old" suffix — [search summary](https://computingforgeeks.com/run-qwen4-35b-a3b-locally/)
- Unsloth's memory guide (RAM + VRAM combined, with the engram on SSD):

  | Bit width | Requirement |
  |---|---|
  | 1-bit | 10–11 GB |
  | 2-bit | 12–16 GB |
  | 3-bit | 17–19 GB |
  | 4-bit | 21–25 GB |
  | 5-bit | 26–28 GB |
  | 6-bit | 29–31 GB |
  | 8-bit | 41 GB |

  Unsloth recommends UD-Q3_K_XL for 16 GB (e.g. RTX 5080) and UD-IQ4_XS as the start point for 24 GB — [Unsloth docs](https://unsloth.ai/docs/models/qwen4)
- Measured VRAM:
  - Q4_K_M at 32k on a 4090 used 21.9 GB (22.8 GB with MTP).
  - With `--n-cpu-moe 20`: 12.7 GB.
  - With a 6 GiB expert cache: 18.9 GB.
  - RAM RSS was 1.3 GiB with lazy mode on vs 14.7 GiB with it off, at the same speed.

  Source: [computingforgeeks](https://computingforgeeks.com/run-qwen4-35b-a3b-locally/)
- 16 GB real-world config: an RTX 4060 Ti 16 GB with 15 GB DDR4 ran UD-Q3_K_XL with these settings:
  - `-ngl 99 --n-cpu-moe 25 --moe-cache-mib 1536`
  - `--load-mode none --lazy-mode on -ot per_layer_token_embd=CPU`
  - `-ctk q8_0 -ctv q8_0 -fa on`, MTP draft-n-max 2, ctx 131072

  Results: about 15.5 GB VRAM, about 650 t/s prefill, 46 t/s decode at 48k context and 42 t/s at 86k. `--load-mode none` raised decode from 27 to 45 t/s because it avoids SSD re-reads. The MoE cache gains saturate around 1536 MiB and drop sharply below about 1024 MiB — [HF discussion #43](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/discussions/43)
- 16 GB guide: start with UD-IQ4_XS or Q4_K_M using `-ngl 99 --n-cpu-moe 20 --moe-cache-mib 2048 --lazy-mode on -ot per_layer_token_embd=CPU -c 32768`, and expect a realistic 40–80 t/s. Fall back to UD-IQ3_XXS if that is too tight — [freakyjolly](https://freakyjolly.com/qwen4-35b-a3b-16gb-gpu/)
- Another guide suggests `--n-cpu-moe 23` for UD-Q4_K_XL on 16 GB — [artificialignorance](https://www.artificialignorance.net/run-qwen4-35b-a3b-8gb-12gb-16gb-gpu/) (via search summary)
- 16 GB card issue report: with ncmoe=40 and no cache, about 21 t/s. With an 8192 MiB cache, about 48 t/s (UD-Q4_K_XL, q8_0 KV). UD-IQ4_XS ran at about 63 t/s and UD-Q4_K_M at about 48 t/s, both using about 13 GB VRAM — [Strata issue #7953](https://github.com/Niko1221/Strata/issues/7953) (that issue is about the Strata engine being slower, about 10 t/s, than llama.cpp on the same card)
- RTX 5080 (16 GB) reportedly ran with the whole model on GPU at about 120 t/s using 12.8 GB VRAM on llama.cpp b12973. The quant was not captured in the summary — [Thomas Wilde Tech](https://thomaswildetech.com/software-development/ai-agents/hardware-comparison/qwen4-35b-a3b/) (via search summary; unverified)
- Unsloth decode with vs without the expert cache: on 16 GB, 127 vs 70 t/s. On 24 GB, 131–138 vs 69–72. On 8 GB, 95 vs 53 — [Unsloth docs](https://unsloth.ai/docs/models/qwen4) (vendor-reported, NVIDIA)
- Q4_K_M on one 4090 at 32k: 157.9 t/s with no MTP and 177.7 with MTP depth 1 (acceptance 0.77). With 20 MoE layers on CPU: 31.9–33.5 t/s, rising to about 143 t/s with a 6 GiB cache (repeated prompt, best case) — [computingforgeeks](https://computingforgeeks.com/run-qwen4-35b-a3b-locally/)
- Recommended MTP depth is 2. Acceptance is about 0.89 at depth 1, 0.68 at depth 2 and 0.48–0.51 at depth 3, for roughly 1.3x faster decode — [Unsloth docs](https://unsloth.ai/docs/models/qwen4)
- Non-GGUF formats:
  - FP8 for vLLM: 39.7 GB weights + a 20.5 GB table pinned in host RAM. It needed TP=2 on two 4090s — [computingforgeeks](https://computingforgeeks.com/run-qwen4-35b-a3b-locally/)
  - MLX 4-bit: perplexity +3.94% vs BF16, text-only — [Unsloth docs](https://unsloth.ai/docs/models/qwen4)
  - The official card links about 1,128 community quants but lists no specific FP8, AWQ or GPTQ — [HF model card](https://huggingface.co/Qwen/Qwen4-35B-A3B)
  - A community "Smart-16GB" GGUF exists — [Jfish123/Qwen4-35B-A3B-Smart-16GB-GGUF](https://huggingface.co/Jfish123/Qwen4-35B-A3B-Smart-16GB-GGUF) (not examined)

### Inferences
Concrete pick for RX 9070 XT 16 GB + 64 GB DDR4 + i5-10600K:
- **Default pick: UD-Q4_K_XL or UD-Q4_K_M** (35–36 GB file) with:
  - `--lazy-mode on -ot per_layer_token_embd=CPU`
  - `--load-mode none`, or keep mmap. With 64 GB RAM the page cache will hold the table anyway.
  - `-ngl 99 --n-cpu-moe ~20–25 --moe-cache-mib ~1536–2048`
  - `-ctk q8_0 -ctv q8_0`, 32k–128k context
  - MTP depth 2

  Peers on 16 GB NVIDIA cards report about 45–63 t/s with similar settings. DDR4 and the 6-core CPU may land the 9070 XT lower.
- **If quality headroom matters more than speed: UD-Q5_K_M or UD-Q6_K.** With 64 GB RAM these fit (about 20–29 GB of non-table weights split between VRAM and RAM). Expect decode speed to drop, roughly 40–50 t/s by analogy with the Q6_K figure on a 24 GB card.
- **For maximum speed with everything on GPU: UD-IQ3_XXS to UD-Q3_K_XL.** That is about 17–19 GB non-table by Unsloth's guide, so a few MoE layers may still need offloading, or use IQ2_M.
- Q8_0 is feasible with 64 GB RAM, but the gain over Q6 is small (KLD 0.017 vs 0.025) and most experts would sit in DDR4.
- The 1.3 GiB RSS with lazy mode shows the table can stay on NVMe. But because the 4060 Ti user saw decode drop from 45 to 27 t/s with mmap SSD re-reads, a 64 GB system should keep the table in RAM.

### Gaps
- Bartowski's Qwen4 GGUF repo could not be read (HTTP 401 at the guessed URL `bartowski/Qwen_Qwen4-35B-A3B-GGUF`), so there are no bartowski sizes or non-UD standard Q2_K, Q3_K_M or Q5_0 sizes.
- No official Qwen GGUF repo was confirmed. There is also a conflict in the ggml-org Q4_K_M size (30.64 GiB vs 36.0 GB).
- No AWQ, GPTQ, MXFP4 or NVFP4 Qwen4 releases were checked.
- No AMD or RDNA4 Qwen4 speed data.

## Q5: Quality vs quant level

### Takeaway
Unsloth's KLD sweep (11 eval sets) shows a smooth curve with no cliff until below 3-bit:
- UD-Q3_K_XL: KLD 0.057, 91.4% top-1
- UD-Q4_K_XL: KLD 0.0375, 93.2%
- UD-Q6_K_XL: KLD 0.025, 94.5%
- UD-Q8_K_XL: KLD 0.017, 95.5%

Tool calling and long-context RULER only clearly degrade at UD-IQ1_S/IQ1_M. The 1–2-bit quants can loop.

### Cited Findings
- Mean KLD and top-1 agreement by quant:

  | Quant | Mean KLD | Top-1 agreement |
  |---|---|---|
  | UD-IQ1_S | 0.3008 | 80.10% |
  | UD-IQ1_M | 0.2458 | 81.99% |
  | UD-IQ2_XXS | 0.1935 | 84.00% |
  | UD-IQ2_XS | 0.1616 | 85.42% |
  | UD-IQ2_S | 0.1312 | 86.80% |
  | UD-IQ2_M | 0.1084 | 88.00% |
  | UD-Q2_K_XL | 0.0928 | 88.98% |
  | UD-IQ3_XXS | 0.0760 | 89.96% |
  | UD-IQ3_S | 0.0664 | 90.66% |
  | UD-Q3_K_XL | 0.0569 | 91.39% |
  | UD-IQ4_XS | 0.0532 | 91.83% |
  | UD-IQ4_NL | 0.0474 | 92.34% |
  | UD-Q4_K_S | 0.0429 | 92.72% |
  | UD-Q4_K_M | 0.0387 | 93.20% |
  | UD-Q4_K_XL | 0.0375 | 93.20% |
  | UD-Q5_K_S | 0.0319 | 93.78% |
  | UD-Q5_K_M | 0.0292 | 94.00% |
  | UD-Q5_K_XL | 0.0278 | 94.20% |
  | UD-Q6_K | 0.0259 | 94.35% |
  | UD-Q6_K_XL | 0.0247 | 94.52% |
  | UD-Q8_K_XL | 0.0171 | 95.49% |

  Source: [Unsloth docs](https://unsloth.ai/docs/models/qwen4)
- A Q8_0 engram cut mean KLD by about 6% on UD-Q4_K_XL. Dropping UD-Q8_K_XL's engram to IQ4_NL raised mean KLD by 33% — [Unsloth docs](https://unsloth.ai/docs/models/qwen4)
- BFCL v3 tool calling: UD-IQ1_S scored 0.818 vs UD-Q8_K_XL 0.870, and UD-IQ1_M was -3.0 (CI includes zero). Other quants were within about 1 point. On RULER at 32k/64k/128k, UD-Q8_K_XL scored 1.000, and only UD-IQ1_S was clearly lower (0.983) — [Unsloth docs](https://unsloth.ai/docs/models/qwen4)
- Vision (300 items, mmproj-BF16) scored 0.868–0.888 for UD-Q4_K_M and above vs 0.873 for UD-Q8_K_XL. No lower-bit vision results were published — [Unsloth docs](https://unsloth.ai/docs/models/qwen4)
- Small quants (IQ1_S, IQ1_M, IQ2_XXS) may loop. Use min_p 0.01 and presence_penalty 1.5 — [Unsloth docs](https://unsloth.ai/docs/models/qwen4)
- No GGUF perplexity table has been published. Unsloth's card said its benchmarks were "being finalized" — [unsloth GGUF card](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF)

### Inferences
- The step from UD-Q3_K_XL to UD-Q4_K_XL (KLD 0.057 to 0.0375) is the largest quality gain for the size cost in the range a 16 GB card can handle. Beyond Q5_K_M, returns diminish (0.029 to 0.017 for 20 GB more).
- The engram table's precision matters (33% KLD increase when quantized to IQ4_NL), so keep the default Q8_0 table. With 64 GB RAM it costs nothing in VRAM.

### Gaps
- All KLD data comes from Unsloth (vendor) for its own UD quants. There is no independent comparison of bartowski, ggml-org or standard K-quants yet, and no community perplexity numbers found.

## Q6: KV cache size and quantization options

### Takeaway
Only the 10 QSA layers keep a standard KV cache, with 2 KV heads × 256 dim. Gated DeltaNet layers use a fixed-size recurrent state. The KV cache is therefore tiny: about 20.6 KiB per token in bf16, including the indexer keys. That is about 660 MiB at 32k and about 5 GiB at 262k in f16, roughly halved with q8_0 KV (2.7 GiB at 262k). On 16 GB, 128k context with q8_0 KV has been run alongside expert offload.

### Cited Findings
- KV cache is 20.625 KiB per token in bf16, covering main K/V plus pooled indexer keys — [Raschka gallery](https://sebastianraschka.com/llm-architecture-gallery/models/qwen4-35b-a3b.md)
- QSA KV heads: 2, head dim 256, across 10 of 40 layers. Indexer key head dim is 128 — [HF model card](https://huggingface.co/Qwen/Qwen4-35B-A3B)
- llama.cpp at 262,144 context: f16 KV is 5,120 MiB and q8_0 is 2,720 MiB. Only 10 of 40 layers are attention layers — [computingforgeeks](https://computingforgeeks.com/run-qwen4-35b-a3b-locally/); [freakyjolly](https://freakyjolly.com/qwen4-35b-a3b-16gb-gpu/)
- At 256k with q8_0 KV and MTP 1 on a 4090: 48–49 t/s, vs about 158–178 t/s at 32k, so long context still slows decode — [computingforgeeks](https://computingforgeeks.com/run-qwen4-35b-a3b-locally/)
- A user ran 131k context with `-ctk q8_0 -ctv q8_0 -fa on` on 16 GB. Decode was 46 t/s at 48k and 42 t/s at 86k — [HF discussion #43](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/discussions/43)
- vLLM with MTP on reduced KV token capacity a lot: 14,385 tokens with MTP vs 83,700 without, at 8K on 24 GB cards — [computingforgeeks](https://computingforgeeks.com/run-qwen4-35b-a3b-locally/)
- The BeeLlama fork reports native Vulkan FlashAttention decode for several quantized K/V types — [BeeLlama v0.4.5](https://newreleases.io/project/github/Anbeeld/beellama.cpp/release/v0.4.5)

### Inferences
- Arithmetic from 20.625 KiB/token:

  | Context | bf16/f16 | q8_0 (approx.) |
  |---|---|---|
  | 32k | about 660 MiB | about 350 MiB |
  | 128k | about 2.6 GiB | about 1.4 GiB |

  The q8_0 values are scaled by the reported 2720/5120 ratio. The Gated DeltaNet recurrent state is fixed per sequence and does not depend on context length. Its size was not found.
- On a 16 GB card, KV is not the limiting factor at ≤64k context. Using f16 KV at 32k costs only about 300 MiB more than q8_0. Quantized KV mainly matters for 128k+ or for freeing VRAM for more resident experts.
- On RDNA4, whether quantized K/V with flash attention runs on the GPU or falls back depends on backend support. Vulkan FA support for quantized K/V is reported in the BeeLlama fork, but I did not confirm it for mainline HIP or Vulkan.

### Gaps
- Size of the Gated DeltaNet recurrent state per sequence.
- Whether q4_0 KV is supported or advisable for QSA, and whether the indexer cache can be quantized.
- Confirmation that mainline llama.cpp on ROCm/Vulkan RDNA4 supports flash attention with quantized KV for this architecture.
