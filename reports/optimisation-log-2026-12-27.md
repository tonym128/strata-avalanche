# Optimisation Log — 2026-12-27

Follow-up to `reports/optimisation-log-2026-12-25.md` and `HANDOVER.md`. Hardware: RX 9070 XT 16 GB (`gfx1201`, 64 CU), `UD-IQ2_M`, 128K context, `SPEC=8`, DFlash2 drafter.

## Headline result: `v0.2.42g` live

Enabling **R9700 DFlash2 attention WMMA + `gemm4_26`** (`STRATA_R9700_16G=7`) while disabling the slower/noisier sub-features (`DF2_TREE=0 DF2_CHAIN=0 DF2_SPARSE_KV=0 DF2_HEAD_Q4=0 DF2_VOCAB=0 DF2_GEMM_WMMA=0`) delivered a consistent, `ms/round`-proven improvement across all 7 text kinds and a **-13.2% faster 20-task coding gate** with zero errors:

| Gate | `v0.2.42f` (previous live) | **`v0.2.42g` (new live)** | Delta |
|---|---:|---:|---:|
| **7-kind `drafter_eval` mean `ms/r`** | 11.92 (11.50, 12.01, 12.26) | **11.29** (11.30, 11.28) | **`-0.63 ms/r` (-5.3%)** |
| **7-kind geomean `tok/s`** | 296.4 (289.6–306.4) | **302.3** (302.2, 302.3) | **+2.0%** *(+3.1% paired in R10)* |
| **20-task coding gate (`agent_eval`, greedy)** | 20/20, 60/60, 0 broke, 35,798 tok, 131 turns, `{}` | **20/20, 60/60, 0 broke, 35,329 tok, 130 turns, `{}`** | **`296.8 → 257.7 s` (-13.2%)** |

Rollback: `~/Projects/strata-avalanche/scripts/switch_engine.sh v0.2.42f` (untouched).

Live verification (`v0.2.42g_live`):
- `smoke.py`: chat, thinking (0.9 s), tool call (0.3 s), and image (0.8 s) all pass.
- `ab_msr.py`: `287.3 tok/s`, `tok/r=3.18`, `acc=0.663`, `ms/r=11.064` (`text=620f9221ebb8`).
- Container: `strata-avalanche:local | running (healthy)`, power profile restored to `power-saver`.

## Earlier backlog items completed

- **Leftover 2.6 GB files:** deleted `IQ2_S` and `IQ2_XS` under `docker/strata-qwen4/data/{packs,mtp}` (~2.58 GB). `UD-IQ2_M`, `UD-Q3_K_XL`, `UD-Q4_K_XL` intact.
- **OpenCode display name:** updated `~/.config/opencode/opencode.json` (`strata-qwen4`) from `UD-Q3_K_XL` to `UD-IQ2_M`. Verified SearXNG plugin healthy (27 results, 0 unresponsive engines).
- **Staged NES game (`v0.2.42f-staged`):** finished in 9.4 min (108 turns, 130,659 tokens, ~236 tok/s effective) — did not pass stage 1 within the 130K-token cap (`errors: 2`, `repeats: 4`, `shortened: 2`). Log: `benchmarks/nes-game-2026-12-26/staged.log`.
- **Copy-aware windows (CPU measurement from `engine.log`):**
  - All history (11,066 reqs, 21.45M tok): **13.2%** suffix-accepted tokens, 9.2% heavy copy reqs (3.4% tok), ceiling +7.0% to +11.0%.
  - Last 300 reqs (`v0.2.42f` era, 353K tok): **5.4%** suffix-accepted tokens, 1.0% heavy copy reqs (**0.2%** tok), ceiling **+2.8% to +4.2%**. Held off on building per `HANDOVER.md`.
- **3-bit crash hunt (`LFUSE` split, `crash97.sh`, 10 min each):**
  - `x-nolfuse-only` (`LFUSE`/`LFUSE_PAIR` off): 0 faults in 608 s (68 jobs).
  - `x-nommvf-pad` (`MMVF_ROWS`/`GRID_PAD` off): 0 faults in 607 s (68 jobs).
  - Inconclusive at 10 min each; longer runs or a no-lane-swaps build are still needed.

## Profiling live `v0.2.42f` (`rocprofv3`, `V42F_PROFILE`)

252,067 decode launches at 32K prompt (4.49 s wall, 2.75 s GPU busy = 61.2%):

| Rank | % | Total ms | Calls | µs/call | Kernel |
|---|---:|---:|---:|---:|---|
| 1 | 17.2% | 472.7 | 27,083 | 17.5 | `native_mmvq_multi_kernel` (incl. `SmallTraits<Q40Block, 4>` vocab head: 102.7 ms in 198 calls, 518.8 µs/call) |
| 2 | 9.6% | 263.9 | 8,192 | 32.2 | `native_gu_iq3_r97_kernel<18>` (`IQ3_XXS` gate/up) |
| 3 | 7.8% | 213.7 | 10,971 | 19.5 | `gemm4_rows_kernel` (**DFlash2 Q4_0 drafter — target of `v0.2.42g`!**) |
| 4 | 5.4% | 147.7 | 16,686 | 8.9 | `gr_down_q8_r97_kernel` |
| 5 | 5.3% | 145.8 | 8,192 | 17.8 | `native_down_iq3s_r97_kernel` |
| 6 | 5.0% | 137.1 | 2,560 | 53.5 | `block_topk_wide_kernel` |
| 7 | 4.7% | 130.0 | 16,686 | 7.8 | `gr_up_q8_r97_kernel` |
| 15 | 2.1% | 58.4 | 2,048 | 28.5 | `native_gu_fused_kernel<22>` (`IQ2_S` gate/up, 28.5 µs/call) |

`UD-IQ2_M` expert tensor breakdown (from GGUF header):
- `gate/up` (82 tensors): `IQ3_XXS`: 64 (78%), `IQ2_S`: 16 (20%), `Q4_K`: 2 (2%)
- `down` (41 tensors): `IQ3_S`: 32 (78%), `IQ3_XXS`: 8 (20%), `Q4_K`: 1 (2%)

## Rounds 1–11 summary (what was tested & rejected)

Key methodological lesson: raw `ab.py` `tok/s` moves ±5% from draft acceptance (`tok/r`) alone when a non-bit-exact switch changes text slightly. All final decisions used **`ms/round`** (`ab_msr.py`) plus the 7-kind `drafter_eval` and 20-task coding gate.

- **Winner (promoted as `v0.2.42g`):**
  - `STRATA_R9700_16G=7` + `DF2_TREE=0 DF2_CHAIN=0 DF2_SPARSE_KV=0 DF2_HEAD_Q4=0 DF2_VOCAB=0 DF2_GEMM_WMMA=0`
  - R8/R9 `ab_msr.py`: mean `11.189 ms/r` (`285.0 tok/s`) vs. base mean `11.444 ms/r` (`272.8 tok/s`).
  - R10/R11 7-kind: `11.30 / 11.28 ms/r` (`302.3 / 302.2 tok/s`) vs. base `12.01 / 11.50 / 12.26 ms/r` (mean `11.92 ms/r`).
  - R11 stacking checks: `champ_hq4` `11.30 ms/r` (`304.8 tok/s`), `champ_voc` `11.33 ms/r` (`305.4 tok/s`), `champ_skv` `11.40 ms/r` (`305.6 tok/s`), `champ_gemm4_21` `11.47 ms/r` (`297.1 tok/s`). Kept all three extras `0` for lowest `ms/r` and tightest risk surface.
- **Rejected (false wins caught by `ms/r`):**
  - `STRATA_R9700_Q4_MOE_HYBRID=1`: looked like +1.7%–+2.2% on Docker `ab.py` tok/s, actually `+0.09 ms/r` slower on host (`11.06` vs. `10.97 ms/r`) from extra hybrid launch overhead.
  - Custom `native_gu_wmma_iq3xxs_r97_kernel` (`build-42/src-ours/engine/src/kernels/cuda/iq_kernels.cu`, opt-in `STRATA_R9700_Q4_MOE_HYBRID_XXS=1`, default OFF): compiled cleanly, passed prose + 19/20 coding gate, looked like `303.7 tok/s` (+2.4%), actually `+0.23 ms/r` slower (`11.21` vs. `10.98 ms/r`) — higher draft acceptance masked the extra launch cost.
- **Rejected (slower or noise):**
  - `DF2_G7` with defaults (281.6), `DF2_G7+C8` (278.5), `ATTN_FLASH` (281.5), `ATTN_SLOTS_WMMA` (281.6), `ATTN_LANECELL` (282.9), `RDNA_MMVQ` (281.3), `Q8_WMMA+DPP` (254.9), `MOE_WMMA=1` (280.6), `WIN_NS=1` (286.6), `GDN_SPLIT8` (286.3), `MOE_TC_MIN={6,8}` (285.7/283.4), `WIN_TC_MIN=4` (285.5), `HC_PERSIST` (noise in ABBA: 11.506 vs 11.483), `GRAPH_PRIO` (11.009 vs 11.017), `GDN_DEFERRED` (11.104), `HC_Q8` (11.077), `L2_PF=1` (12.041), `FUSE_HEAD_GR` (11.701), `GDN_SPLIT` (11.695), `PACK_S8` (11.725), `STRATA_DF2_GEMM4={50,51,21,22}` (all slower than `gemm4_26`).
- **Verified actively helping (regressed when disabled):**
  - `MOE_LDS8` (11.528), `MOE_GU8` (11.516), `SH_WMMA` (11.358), `VHEAD` (11.315), `ATTN_WMMA` (11.075).
- **`v0.2.42` vs `v0.2.44`:** almost all upstream changes are in `hy4flash/`; no meaningful Qwen4 `core/` upgrades, so staying on `v0.2.42`.
