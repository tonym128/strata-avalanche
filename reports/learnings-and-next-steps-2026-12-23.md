# Learnings and next steps — 2026-12-23

Companion to `reports/Qwen 35B A3B on RX 9070 XT.md` and the benchmark record in
`benchmarks/long-context-2026-12-22/` (commits `bfd7e58`, `b70b91c`). One sentence of
context: the strata engine serves this project's development chat, so every benchmark ran
in a deliberate container-down window, and every measurement had to survive that constraint.

## What was run

- **58-case matrix** (2026-12-22 night, 2h48m, zero failures): Qwen4-35B-A3B at UD-Q3_K_XL
  and UD-Q4_K_XL, 32k/64k/128k prompts, champion presets, MTP speculation, one-factor sweeps,
  base repeats.
- **12-case confirmation block** (2026-12-23 morning): 3× each of Q3 base 128k/64k,
  Q3 kv=q4_0 128k, Q3 kv_res=65536 64k.
- **rocprofv3 trace** of the exact Q3 128k case: 627,570 kernel rows + 50,994 copy rows,
  221 MiB, first-attempt success with `--kernel-trace --memory-copy-trace --output-format csv`.

## Learnings

### Benchmarking method

1. **A single decode run is worthless; ±40% is the noise floor.** Identical presets measured
   121.2 then 90.7 t/s (Q3 128k) and 67.8 then 125.3–127.1 t/s (Q3 64k — a 2x error from one
   run). The mechanism is speculative decoding: acceptance swings 0.42–0.77 between identical
   runs, output streams diverge, and tokens-per-round amplifies the difference. Quote ranges
   from ≥3 repeats or don't quote.
2. **Test standouts first.** Both single-run "winners" (170.7 and 130.4 t/s) dissolved under
   three repeats each. The one that survived scrutiny was a *loss*: the original 64k number was
   an outlier.
3. **The harness matters as much as the cases.** `run_matrix.py`/`run_window.py`'s kill-safe
   pattern — detached watchdog that restarts the container if the script dies, abort marker,
   resume-by-label, "avalanche tree quiet" guard against mid-build binaries — made it possible
   to benchmark an engine that is also the live service, unattended, with zero lost runs and
   zero manual babysitting. Reuse this pattern for any container-down benchmark.
4. **Keep comparison conditions identical.** The host caps RLIMIT_MEMLOCK at 8 KiB while the
   production container sets `memlock: -1`; the engine measures up to 6% faster decode with the
   lock. The rerun deliberately stayed under the same (host) conditions as the baseline so the
   numbers are comparable, at the cost of being slightly conservative vs production.
5. **rocprofv3 1.4.2 csv output works** despite its help text calling csv "deprecated"
   (the deprecation note points at rocpd tooling, not a failure). Overhead was modest:
   99 vs ~118 tok/s untraced; ~220 MiB per 3-minute case. The rocpd→csv fallback chain in
   `run_window.py` was never needed.

### Engine performance findings

6. **Prefill is compute-bound and clean.** ~98% GPU busy in the trace; expert DMA streaming is
   fully overlapped. Q4's +13% prefill over Q3 (1,309–1,461 vs 1,153–1,225 t/s, no overlap in
   10 runs) is the one unambiguous result in the whole matrix.
7. **Steady-state decode is launch-bound, not bandwidth-bound.** 320k kernel dispatches in 5 s
   (63.6k/s, 11.6 µs mean kernel), 74% GPU busy, and the idle is 317k sub-10µs inter-kernel
   gaps — dispatch latency. Zero 1–10 ms gaps. Expert DMA copies are 2% of the timeline.
8. **The engine's own wait counters overstate the GPU-side cost.** "Wait for rings 17.5 ms/round"
   and "decode waited 8.7 ms/round in the fetches" are host-pipeline waits that the trace shows
   largely pipelined behind GPU compute. Read engine counters as host-side pressure, not GPU idle.
9. **The RAM tier bites at decode start, not steady state.** ~1.5 s near-idle window plus a
   6,228-copy expert burst (788 ms of DMA) fills the cache before the first round.
10. **Placement works.** Zero file reads during decode (GGUF fully page-cached + 13 GiB
    page-locked RAM tier), Q3 holds ~40% more expert-cache slots than Q4 (7,483 vs 5,370).
    The KV knobs (q4_0 quant, 65,536 residency) showed no reproducible effect.
11. **Decode time = speculation yield × dispatch overhead.** Tokens-per-round swung 2.3→3.8
    across runs while expert DMA stayed ~2%. The acceptance rate is the multiplier that matters.

### Environment

12. VRAM headroom while serving is ~105 MiB — no GPU smoke tests are possible while the engine
    is up; benchmark windows must be exclusive by construction.
13. Disk is 91% full (90 GB free): large regenerable artifacts (trace CSVs) stay out of git;
    the repo's large-artifact convention (`.gitignore` + drop commits) held up.
14. No remote existed for the strata workspace; this push creates one (private).

## Update, 2026-12-23 afternoon: the dispatch-idle A/B window (#2, done)

Next-step #2 got its window: 24 runs (6 configs × 4 reps, control first each rep, kill-safe
pattern reused via `run_flags.py`) A/B-ing the engine's existing launch-count-reduction flags
on the Q3 128k champion preset. Full table and verdict in the main report's "The dispatch-idle
attack" section; F_ rows are in `results.jsonl`, raw engine output in `raw/F_*`.

1. **QFUSE won, modestly and stably**: median 127.7 t/s (vs base 119.1), lowest rings-wait in
   3 of 4 paired reps, tightest spread of the window. Adopted into production `STRATA_ENV`.
2. **The ROUTE_WIN control paid for the whole window**: production never set it; switching it
   off cost 7–11% decode — consistent with the engine's own +9% R9700 measurement. Adopted too.
   Lesson: benchmark harnesses bake in assumptions (`run_matrix.py`'s COMMON_ENV) that silently
   diverge from production; diff the two before trusting a "champion preset" number.
3. **MEGAKERNEL is a failure-mode lesson**: 2 of 4 reps cratered to 21–28 t/s with 80–110 ms
   rings; one tripped the engine's 1.5 s spin guard, the other ran slow the whole time without
   tripping it. The other 2 reps were fine. Good draws don't rescue a flag whose bad mode is a
   5x slowdown.
4. **Harness bug found and fixed**: `run_matrix.py` built its env with `dict(os.environ,
   **COMMON_ENV, **cfg["env"])`, which raises `TypeError` when a case overrides a COMMON_ENV
   key (the `nowin` control did exactly that and crashed the first window mid-run). Fixed to
   dict-literal merge so case env wins. The kill-safe watchdog did its job: container was
   restored automatically within seconds of the crash.
5. Not done: a confirmation trace of QFUSE (mechanism inferred from rings-wait, not observed).
   The +10–35% the trace's idle budget suggested remains unclaimed — the flags recovered
   single digits.

## Update, 2026-12-23 night: the megakernel grid probe

The disqualified megakernel got one more question: was its failure a grid-sizing bug rather
than an RDNA4 mismatch? The kernel is a Strata-rdna3 port documented for gfx1100..gfx1151,
its persistent grid is sized from `cudaDevAttrMultiProcessorCount` × occupancy less a
reservation (`compute_safe_persistent_grid`). Two short windows (`P_` grid probe, `FU_`
follow-up) and a standalone HIP probe answered it:

1. **The engine mis-sizes the chip.** The probe line printed `CUs 32, occupancy 3 blk/CU,
   safe grid 90` on a card lspci/rocm-smi identify as a 64-CU Navi 48; an independent HIP
   program (`cu_probe.cu`, ROCm/HIP 7.17) confirms `multiProcessorCount = 32` — a platform
   reporting quirk, not a Strata constant. 90 blocks into an unknown actual capacity is the
   oversubscribed persistent grid behind the stalls and silent slowdowns.
2. **Forcing the grid down fixes behaviour, not the ranking.** Sweep monotonic: 90 stalls
   both reps (phase 1 this time), 48 → 70 t/s, 32 → 89.5 t/s, 16 → 121.5 t/s. Follow-up
   reps: mk32 123.5 / 127.1 t/s with rings 14.2 / 13.7 ms and no guard trips; mk16 flaky
   again (49.5 t/s, rings 31.0); QFUSE control 134.0 t/s (rings 13.10); mk32+QFUSE 121.7
   (no additive gain); base control 97.3 (another bad draw).
3. **Verdict: don't adopt; report upstream.** Best clean megakernel runs do not beat the
   shipped QFUSE config. The useful output is the bug report material: 32-CU report on a
   64-CU gfx1201, default grid 90, guard trip evidence, sweep data, and the probe patch
   (`patches/avalanche-mk-grid-probe.patch`) + `cu_probe.cu`.
4. **Calibration note**: even with a clean grid the megakernel only addresses the GDN dense
   chain; the mmvq expert kernels (28% of GPU busy time) are not in scope — the dispatch
   idle's generous prize estimate (+10–35%) was never in this flag's reach.

## Correction, 2026-12-24: many slow runs were CPU-slowed

Re-reading the saved outputs (no new runs) showed that the notes above blame speculation for variance that mostly
sits in the CPU expert pool. Where they conflict, this section wins.

| Run | tok/round | rings ms | pool ms | pool GB/s | tok/s |
|---|---:|---:|---:|---:|---:|
| `F_Q3_128k_qf_r3` | 2.63 | 13.5 | 2.9 | 17.2 | 129.8 |
| `F_Q3_128k_base_r4` | 2.63 | 14.8 | 12.5 | 5.0 | 81.7 |

- Over 29 non-megakernel Q3 128k runs (`C_`, `F_`, `P_`, `FU_`), decode speed correlates -0.86 with pool time and
  -0.57 with tokens per round. The latter has the wrong sign for the speculation explanation.
- **64k outlier (learnings 1 and 2):** the slow runs had 16.3 and 13.0 ms pool time; the clean repeats ~2.4 ms.
- **Q3 sweeps from 00:24 to 01:29 on 2026-12-23** (`spec_4`, `pcie`, `chunk`, `fewrows`, `plram`, `reserve`, `base_repeat`)
  were all CPU-slowed and support no conclusion about those settings.
- **Q4 is probably understated.** `A_` 32k/64k ran at 25.7–26.4 GB/s and 99–101 t/s. `A_` 128k was slowed (5.7 GB/s,
  47.9 t/s). The `B_` 128k rows sit at 11–14 GB/s and 64–82 t/s.
- **QFUSE** gains ~4% (127.7 vs 123.0) once the slowed base run is dropped, not ~7%.
- **Megakernel:** the stalls are real, but the root cause given above is not supported. 32 is very likely the WGP
  count, and sizing from 64 would enlarge the grid. The `P_` sweep's trend is confounded: its control and three
  largest grid settings all ran with 10–15 ms pool time.
- **Cause not proven.** Candidates are other CPU load and the `power-saver` profile. The harness recorded neither.
- Some runs have normal pool time but high rings (e.g. `C_Q3_kvres64_r1`, 27.5 ms); those remain unexplained.

## Next steps (superseded: the current ordered list is in `TODO.md`)

Ranked by expected value:

1. **Run the llama.cpp verification the report actually recommends** — an hour of
   `llama-bench` sweeps on this machine replacing the extrapolated tables with measured
   numbers. This is the report's own stated biggest uncertainty and the only open thread that
   changes a recommendation.
2. ~~**Engine-side, if Strata continues: attack the 27% dispatch idle.**~~ **Done 2026-12-23
   afternoon** — 24-run A/B above; QFUSE + ROUTE_WIN adopted into production. The remaining
   headroom (fused mmvq/gr kernels, graph-capturing the whole round rather than flag-level
   fusions) is an engine-code project, not a config one; upstream it as an issue.
3. **Raise speculation yield.** MTP depth/width or draft quality to push tokens-per-round from
   ~2.6 toward 3+; acceptance is the decode multiplier (finding 11).
4. **Explain the 64k outlier mechanism.** Two low draws on matrix night (67.8, 78.7), three
   tight high draws the next morning (125.3–127.1) with the same binary and config. Candidates:
   page-cache state, thermal/power state, or interaction with the preceding 32k case. Until
   explained, treat matrix-night 64k numbers as unreliable.
5. **Re-measure kv=q4_0 with more samples.** It was the tightest configuration of the exercise
   (identical tok/round and acceptance in all 3 runs) and ~7% above the base 128k median. n=3
   is not enough to claim it; n=10 would cost ~30 min of GPU time.
6. **Trace the Q4 128k case** — its decode "collapse" (47.9 then 68.3 t/s) deserves the same
   profiler scrutiny the Q3 case got before writing it off as noise.
7. **Open threads from the matrix, unchanged:** the container-engine `--help` segfault
   (2026-12-22 21:53, PIDs 52045/52174) and the 17:30 gfxhub page-fault root cause. Neither
   blocks anything; both are cheap to revisit.