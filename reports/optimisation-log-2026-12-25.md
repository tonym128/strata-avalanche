# Optimisation loop log, started 2026-12-24 22:59 AEDT

Tony's brief: gather data, decide, act and record it, unattended until the afternoon of 2026-12-25, to get the best
Strata Avalanche for this machine. Questions for Tony are at the end.

## Decisions and actions

| Time | What | Why |
|---|---|---|
| 22:59 | Queued `quant`, `edit`, `host` in that order. The runner waits for an idle CPU before stopping chat. | A `beyond-the-fissure` job is using about one core; CPU load has invalidated earlier runs. |
| 23:01 | Took the queue back before it stopped chat, to do the 2-bit preparation first. | Q4 reads its lookup table from the same disk as the downloads, so running both would have skewed Q4. |
| 23:02 | Downloading UD-IQ2_XS and UD-IQ2_S (13-14 GB each, checked by SHA-256). The second shard is identical to the one on disk. | Read from the file headers: experts including the draft layer are 9.91 and 11.09 GiB. About 0.4 GiB of that is the draft layer, so both should fit the 10.98 GiB expert cache. UD-IQ2_M (12.03) would not. |
| 23:03 | Merged `quant` into a new stage `low`: Q3, Q4, IQ2_S, IQ2_XS at 128k, 4 reps, order reversed every other rep. | One shared control, and TODO task 8 moves ahead of the small settings: it has the largest expected gain. |
| 23:04 | Added stage `quality` (`quality.py`): KL divergence and perplexity on 5,000 fixed tokens, using the engine's own tool. | A 2-bit model must not be chosen on speed alone. |
| 23:52 | Dropped IQ2_XS. | The engine has no GPU kernels for its IQ2_XS/IQ2_S layers and exits at start. |
| 23:52 | Fetching UD-IQ2_M to the NVMe drive, to build a mixed model from its better layers. | IQ2_S leaves about 1.5 GiB of VRAM free with every expert resident. Whole layers can be copied between files without re-quantising. |
| 00:27 | IQ2_S passes the speed gate. Q4 is ruled out as the default on speed (TODO task 3 settled). | Table below. |
| 00:27 | Building five mixes: IQ2_S with one block of 8 layers at Q3 precision (`splice_gguf.py`, `build_mixes.sh`), then stage `scan` scores them and UD-IQ2_M. | Finds which layers deserve the ~0.9 GiB of spare VRAM. Goal: close IQ2_S's quality gap to Q3 without losing full residency. |
| 00:57 | Dropped the custom mix (TODO task 9) and deleted the five test files. UD-IQ2_M becomes the second candidate. | No block of layers dominates the loss. The best mix only matches UD-IQ2_M, which is published and needs no custom build. |
| 00:57 | Running `tune` on IQ2_S: draft count and lookup window at 32k. | These settings do not depend on which 2-bit file wins. |
| 00:58 | Preparing HumanEval (164 programming problems with tests) through the real server. | KL shows drift, not whether answers are good enough. |
| 01:25 | Stopped `tune` between runs (kept its finished runs) and ran the coding test first, at Tony's request. | Background jobs made each timing run wait 5 minutes; the coding test measures correctness, so it needs no idle CPU. |
| 01:50 | Fixed the scorer (it dropped helper functions the problem supplies) and rescored the saved answers. | Three answers had failed only for that reason: one more pass for Q3 and IQ2_S, two for IQ2_M. |
| 01:50 | UD-IQ2_M is now the leading candidate. Running `fit` for its speed at 128k. | It fits whole (11.61 GiB), matches Q3 on the coding test and drifts less than IQ2_S. |
| 02:14 | UD-IQ2_M misses the 10% gate on the 128k prompt (131.7 against 139.5 t/s). Did not reject it. | Its rounds are 20% shorter (16.1 against ~20 ms); it lost on tokens per round, on one text. Over ~200 coding answers it has the best tokens per round of the three. The gate should have used many texts. |
| 02:14 | Use `--vram-reserve-mib 256` with UD-IQ2_M. | With 512 at a 262k context only 10,171 of 10,240 experts fit, and it drops back to the slower graph (128 against 132 t/s). |
| 02:43 | Agent sessions favour the 2-bit models. Queued `atune` (Q3 control and IQ2_M settings, idle CPU), `recall`, `host`. | Tuning on real agent work covers hundreds of replies, instead of one prompt. |
| 04:22 | A busy CPU does not slow UD-IQ2_M; power-saver costs nothing. | Stage `host`. TODO tasks 4 and 5 are settled by the model change. |
| 04:51 | Chose `SPEC=4`, no wider lookup window, K/V stays k8v4. | 8% faster on the same 133 replies, under 1% slower at 128k. |
| 04:55 | Switched production to UD-IQ2_M, 256 MiB reserve, spec 4. | Same coding and recall scores as Q3, all agent projects solved, 20-29% faster decode there, immune to CPU load. |
| 05:09 | Testing 11 engine switches that change GPU launches (stage `launch`), production settings. | The trace shows 21-27% of each round lost between launches. |
| 05:50 | `STRATA_MMVF_ROWS=1` in production. | +2.1% in the benchmark, +3% live, same text. |
| 05:55 | Extending the engine's launch merging to this model, in a copy of the source. | `LFUSE` never took effect here; it should remove about 3 launches per layer. |
| 06:15 | Keep the gate merge, drop the pair merge. | +2.4% against -1.1%, identical output. |
| 06:19 | Testing other layouts for the dense projection kernels (stage `layout`). | The shared expert's `down` kernel takes 5 times as long as `gate` for the same number of weights. |
| 06:50 | No kernel layout adopted. Building a production image with the gate merge only, as `strata-avalanche:lfuse`. | It is the one proven engine change. The current image stays as `before-lfuse-2026-12-25`. |
| 06:52 | Next after the image switch: stage `long`, decode speed at ~100k tokens over 3 texts x 6 tasks (Q3, IQ2_M at spec 4 and 3). | The 128k evidence behind the IQ2_M switch rests on one text. |
| 07:18 | Production now runs the new image with the gate merge. Starting stage `long`. | +1.8% live, identical text, all live checks passed. |
| 07:31 | Keep the new image and `MMVF_ROWS`. Stage `long` restarted (it had not begun). | Prompt reading takes the same time on all three setups. |
| 08:18 | Keep IQ2_M and spec 4. Next: merge `router_top10` with `resident_plan`. | IQ2_M is 22% faster than Q3 at ~100k over 18 replies; spec 3 and 4 tie there. |
| 08:20 | Drop the top-k + plan merge and stop merging launches. Look at choosing the draft length per round. | 14.3 us merged against 13.8 us separate; spec 4 wins on edits, spec 3 on lists. |
| 08:21 | Test `--spec-min-p` (0.3, 0.5) with windows of 4, 5 and 6 on the agent sessions (stage `minp`). | The engine's own setup writes 0.5; production passes nothing, so every round checks a full window. Windows above 4 were never tried. |
| 08:52 | No confidence cut-off; stage `minp` stopped early. | It is 1-2% slower than always drafting 3. |
| 08:52 | Testing drafts over fewer tokens (`dvquick`), then agent sessions with the winner and the engine's stock settings (`dvocab`). | Scoring all 248k tokens for drafts is the largest item in a round. |
| 08:53 | Quality loss: new exam (`exam_eval.py`, 1,200 MMLU-Pro + 150 hard MATH problems) for IQ2_M, Q3 and Q4, and a Q8 reference (downloading, 60 GB). | Tony asked for it. The earlier tests are at their ceiling and used Q4 as reference. |
| 08:53 | Loop extended to 21:00. | Tony: keep testing for the rest of the day, with priority on engine work for the 9070 XT and Qwen4. |
| 09:05 | Qwen4 token list for drafts is live (`EXTRA_ARGS="--mtp-draft-vocab ..."`). | +4.7% live, identical text, all experts still on the GPU, prompt time unchanged. |
| 09:16 | Stage `dvocab`: list, stock settings (with and without cut-off) and yesterday's image settings, first 10 agent projects each. | Gives the measured answer to "how much faster than stock". |
| 09:26 | Stage `dvocab` postponed (it had not begun). Engine work first: single-wave kernel (stage `onewave`), then register lane swaps (stage `dpp`). | Largest inefficiencies found in the generic code for this card. |
| 09:34 | Adopt the single-wave kernel with 2 rows, for the next production image. | +3.6%, identical output. |
| 09:38 | Queue `dpp` (two engine builds, alternating), then a matrix size sweep and `mtpwin`. | Mixed gains in isolation, so the full engine decides. |
| 09:41 | Q8_0 reference downloaded to `/mnt/storage/models/Q8_0` (60 GB, both checksums match). Quality tests run after the speed stages. | Closest reference to the original model that this machine can run. |
| 09:44 | Three more `dpp` pairs after `mtpwin`; then a finer size sweep. | Second pair was disturbed; some sizes take 4x longer than their neighbours. |
| 09:59 | Keep the 32,768 look-back for now; repeat 128k default and 8,192 twice (`mtpwin2`). | No gain at 32k; the 128k default run looks disturbed. |
| 10:05 | Adopt the register lane swaps for the next production image. | Faster in every pair, +2.3% on the clean ones, identical output. |
| 10:06 | Build `STRATA_GRID_PAD` and original Strata; test `pad` after `mtpwin2`. | Some launch sizes cost about 12 us extra; one more row avoids it. |
| 10:13 | Keep the default draft look-back. Record GPU clocks during all further stages. | Repeat shows no clear gain; random slow runs need an explanation. |
| 10:25 | Repeat the extra-workgroup test with 2,048 tokens per run before deciding. | Promising with the merge, but noise is as large as the effect. |
| 10:34 | Adopt the extra workgroup and the shared-expert merge. Start `dvocab` (next image, original Strata, live setup). | +3.6%, identical output, no overlap between runs. |
| 10:35 | Package the three kernel changes as patch 0005; after `dvocab`, run the quality exam and build the image alongside. | The exam scores answers, not speed, so a busy CPU does not matter. |
| 10:46 | Hold the next image back; repeat live and next setup twice with corrected stock runs (stage `stock`) after the exam. | +10% on the median reply, but five stalled replies need an explanation. |
| 10:47 | Stage `stock` now also tests driver-owned host memory (`gtt`), two passes. | The driver paused the GPU for 10-14 s per 4-minute session, live setup included. |
| 10:57 | Image `strata-avalanche:small-launches` (085a256faa24) built in 12 min, contains the new switches; live tag unchanged. | Goes live only after the pause test and the usual checks. |
| 11:25 | Keep IQ2_M. | First exam section: 54.1% against Q3's 54.7%, within noise. |
| 11:43 | Paused. Exam stopped during Q4, all queued stages cancelled, chat back on the live image. | Tony: wait until the Beyond the Fissure video is done. |
| 16:41 | Resumed with stage `stock`. | The session making the video reported it finished and the GPU free. |
| 16:47 | Restart stage `stock`. | First try ran nothing: a web server left over from the exam stopped at 11:43 held the test port. Port check added. |
| 17:21 | New image live. Pause fix not adopted. Next: `stockfix`, then the Q4 exam. | 211.6 -> 228.4 tok/s live, same text, all checks pass. |
| 17:30 | Queue: `stockfix`, Q4 exam, then `examref` (one hour of MMLU-Pro on Q8_0 through llama.cpp, and IQ2_M through llama.cpp as a control). | Q8_0 is too big for the card; the control separates the change of engine from the loss of precision. |
| 17:39 | Quote 1.5x over original Strata as set up (fixed text). Add `stockmax`: original Strata with all our switches it knows. | Without it, new code and unused options cannot be told apart. |
| 18:29 | Keep IQ2_M. Q8_0 reference running at about 14 questions a minute. | No measurable loss against Q3 or Q4 in either exam. |
| 19:09 | Keep IQ2_M as the launch model. | 52.6% against 52.1% for Q8_0 on the same 877 questions. |
| 19:14 | Describe the lead over original Strata as three quarters tuning, one quarter new code. | 136 -> 186 tok/s with its own unused options, 203 with ours. |
| 19:14 | Queue `spec5` after the llama.cpp control: 4 drafts a round against 3. | Drafting costs less since the token list; last speed stage today. |
| 19:21 | Quality work done for today. | IQ2_M within about 3 points of Q8_0 at worst, on the same engine. |
| 19:29 | Measure current Strata (v0.2.42) before any launch claim or pull request. | Our base is 2,938 commits old; the workgroup fix is already released there. |
| 19:34 | Keep three drafts a round (`SPEC=4`). | Four gives about +1% at best, hidden by driver pauses. Retest once the pauses are fixed. |
| 19:34 | Run `now`: the official v0.2.42 RX 9070 package against our image, plain and with all our settings. | Decides whether Avalanche should move to current Strata. |
| 19:48 | Tony: keep testing and changing the engine until tomorrow (2026-12-26), then use the new engine. The 21:00 stop no longer applies. | His message this evening. |
| 20:16 | Build v0.2.42 from source with our three kernel changes; `STRATA_HIP_FAST_DEC=0`, `STRATA_GDN_SPLIT=0`. | Our compiler closes most of the decode gap; both switches cost time on this card. |
| 20:26 | New engine: `--kv int8 --kv-resident 24576 --prefill 16384 --expert-cache 10240`. | Reads ~30% faster than `k8v4` at the same round time, and all experts still fit. |
| 20:47 | Use the 7.10 maths libraries for prompts if the exams pass; build the container image now. | +44% prompt speed at the same decode; the engine itself stays on the newer compiler and runtime. |
| 21:06 | Exams pass: v0.2.42 goes to the container test. | 53.4% and 90.0%, within chance of the old engine and Q4. |
| 21:08 | First switch rolled back after a minute. | The image missed `libamd_comgr_loader.so.1`; the build now checks for it. |
| 21:14 | v0.2.42 image live for testing; chat, thinking, tool, image, 14k (3/3) and 105k (20/20) pass. | Kept while `live3` compares the containers. |
| 21:42 | Drop the 7.10 maths libraries; image `v0.2.42b` uses only the container's own. | Same speed in the container, one dependency less. Exams repeated on exactly this setup. |
| 22:00 | v0.2.42 stays live: exams on the live container 642/1,200 and 134/150. | -0.6 points (-2.1 to +0.9) and -1.3 (-4.5 to +1.9) against the old engine. |
| 22:00 | Next: decode. Trace v0.2.42 (`tr42`) against this morning's traces. | Writing per round has not improved yet. |
| 22:03 | Image `v0.2.42b` (no 7.10 maths libraries) is live. | Same binary and same reply text as `v0.2.42`; 224 tok/s; 14k in 2.9 s, 105k in 21.5 s, 23 of 23 facts; tool and image pass. About 81 MiB of GPU memory free after the 105k prompt (old engine this evening: 57 MiB at the last recorder sample), so a long soak is still needed. |
| 22:15 | 40 minute soak on the live container (`soak.py 40`), then `gr42`. | Mixed chats, pairs, long documents, tools, with checked answers. |
| 22:18 | Build `strata-42gate`. | The shared expert's gate merge never ran for Qwen4. |
| 22:55 | Soak passed: v0.2.42 stays the live engine. | 401 jobs in 40 minutes (154 long documents, 48 pairs), 0 bad, no GPU pauses, least free GPU memory 67 MiB and steady. |
| 22:56 | GPU lent to another session of Tony's (a short video clip); chat stopped, `gr42` and `gate42` on hold. | Card empty (457 MiB). Restart chat and the stages when it reports back. |
| 23:21 | GPU returned; `gr42` and `gate42` started, chat restarts after them. | Card empty when it came back. |
| 23:31 | Gated residual block sizes: keep the defaults. Gate merge: worth adopting. Next: `arch42`, our merge together with `Q4_ARCH`. | +2.0% with the same text; `Q4_ARCH` +2.9% but needs exams. |
| 23:35 | `arch42`: `Q4_ARCH` and our merge together are the candidate; exams before it goes live. Next: `st42`. | Round without drafting: base 11.9, gate merge 11.7, `Q4_ARCH` 11.4, both 11.4 ms (`show_verify.py`). |
| 23:40 | Candidate `v42n` = v0.2.42 + `Q4_ARCH=1 ROUTE_GATE=1 FUSE_CONVAB=1`; exams started (`ex42n`). Later merges must keep the text of `v42n`. | `SH_STREAM` rejected: half the speed. |
| 23:43 | Build `strata-42b6`: the extra-workgroup fix for the `B6_MMVQ_ROWS` kernels, which launched exactly 4,096 / 2,048 blocks. Next: `b642`, with `VERIFY_QDEDUP=1` too. | Both were 'no clear gain' on the old base, measured before the fix and with drafting noise. |
| 23:52 | Tony: take stock, make the setup the best it can be, commit and push; then all-night big swings, 5% and up only. | |
| 23:57 | `v42n` passes the exams; goes into the container after `b642` and `df42`. | 638/1,200 and 135/150. |
| 00:02 | Adopt `STRATA_VERIFY_QDEDUP=1`; reject the `B6` kernel; build image `v0.2.42n`. | 11.32 -> 11.22 ms/round, same text; `B6` slower. |
| 00:06 | DFlash2 works on this card and fits. Test it on seven kinds of text before deciding. | Up to 223.8 tok/s against 210.7-213.7 on one document. |
| 00:22 | Engine `v0.2.42n` live; `v0.2.42b` kept for rollback. | 240 against 224 tok/s on the same prompts; reading equal after a restart. |
| 00:33 | Copy the deployment recipe to `docker/avalanche/`, commit and push (Tony asked at 23:52). | `strata-avalanche` has no remote. |
| 00:35 | Queue `dq42` (DFlash2 in Q8_0) and `wc42` (cost of each window row). | From `df42`: ~1.0 ms per extra row on ~7 ms fixed; a cheaper row would help every reply. |
| 01:05 | First DFlash2 comparison void (wrong drafter loaded); fixed, repeated. | Section `dr42`. |
| 01:16 | DFlash2 is the next engine if quality of life checks pass: +4.4% on average, +16% thinking, +10% code. | Section `dr42`. |
| 01:17 | Rewrite the gated-residual down kernel for wide windows: it spills 204 registers at width 8. | Section `wc42`. |
| 01:24 | Spill-free kernel rejected. No more kernel work tonight. | 20.71 against 20.78 ms/round. |
| 01:25 | DFlash2 through the gates: repeats (`dr44`), coding sessions (`ag43`), exams (`ex43`), then the container. | |
| 01:58 | DFlash2 passes every gate; engine `v0.2.42d` live, `v0.2.42n` kept for rollback. | 259 against 240 tok/s, same text; long prompts read 4-11% slower. |
| 02:10 | Reading fix (last-layer prune with taps) rejected. | No gain, text changes. |
| 02:13 | Tune the drafter on this model's replies; chat is down from ~03:55 to ~06:00 for it. | Section `drafter_tune`. |
| 05:26 | Tuned drafter rejected; `v0.2.42d` back up unchanged. | Best setting +1.0%, inside the 1.6% spread of repeats. |
| 05:30 | Open the R9700-only paths for this card in a test build. | Same chip; only the memory check excludes it. |
| 05:52 | R9700 verify + prompt paths with windows of 8: +18.6% writing, reading twice as fast. | Full gate before going live. |
| 06:27 | That combination **held back**: exams pass, but coding sessions use 7 times the tokens. | The prompt family hurts longer prompts. Continue with the verify family alone (`ds1`). |
| 06:58 | `v0.2.42r` live: R9700 verify paths, windows of 8. | +16.4% in the test, 284 against 259 tok/s live, coding sessions 16% shorter; exam differences within chance. |
| 07:22 | Soak passed with a remark: greedy replies are no longer always word for word the same. | One prompt of four, a difference in wording. |
| 07:22 | Matrix-only prompt paths: promising, not live. End of the loop. | Reading 1.9 times as fast, 20/20 sessions, but more tokens than usual; exams not run. |

Decision rule for 2-bit, fixed before any result: at least 10% faster than the Q3 control (clean medians), and a quality
loss small enough to defend. If speed passes and quality does not, look at a mix that spends the spare VRAM on more bits.

## Results

### Speed at 128k (stage `low`, 4 clean runs each, 512 greedy tokens)

| Model | Median tok/s | Range | Round ms | CPU pool ms | Experts in VRAM |
|---|---:|---:|---:|---:|---:|
| UD-Q3_K_XL (production) | 139.5 | 137.5-140.9 | ~20 | 2.4-2.9 | ~7,490 of 10,240 |
| UD-IQ2_S | 161.3 | 160.2-162.3 | ~16.3 | 0 | 10,240 of 10,240 |
| UD-Q4_K_XL | 94.6 | 80.8-98.3 | ~24 | 2.9-3.1 | 5,379 of 10,240 |

IQ2_S is 16% faster. Each model writes its own text, so tokens per round differ (2.63 against 2.76 for Q3); per round, IQ2_S
is about 18% quicker. When every expert is in VRAM the engine switches to a separate "zero-doorbell" graph with no CPU waits.

### Quality on 5,000 fixed tokens (stage `quality`; reference is Q4, not the original model)

| Model | Same top choice as Q4 | KL from Q4 | Perplexity |
|---|---:|---:|---:|
| UD-Q4_K_XL | - | - | 6.40 |
| UD-Q3_K_XL | 89.8% | 0.104 | 6.01 |
| UD-IQ2_S | 85.8% | 0.169 | 5.68 |

IQ2_S drifts further from Q4 but does not predict the texts worse. The perplexity gaps come mostly from the agent segment
(34.8, 28.3 and 22.0), so do not read them as "IQ2_S is better". This does not measure long answers or tool use.

### Which layers deserve more bits (stage `scan`, same 5,000 tokens)

| Model | Experts GiB | Same top choice as Q4 | KL from Q4 | KL without the agent segment |
|---|---:|---:|---:|---:|
| UD-IQ2_S | 10.67 | 85.8% | 0.169 | 0.106 |
| + layers 0-7 at Q3 | 11.47 | 86.7% | 0.161 | 0.096 |
| + layers 8-15 at Q3 | 11.47 | 85.8% | 0.166 | 0.097 |
| + layers 16-23 at Q3 | 11.47 | 86.3% | 0.150 | 0.095 |
| + layers 24-31 at Q3 | 11.78 | 85.9% | 0.163 | 0.097 |
| + layers 32-39 at Q3 | 11.53 | 86.0% | 0.166 | 0.101 |
| UD-IQ2_M | 11.61 | 86.9% | 0.151 | 0.089 |
| UD-Q3_K_XL | 15.03 | 89.8% | 0.104 | 0.054 |

### Coding test: HumanEval, answers executed (stage `code`, greedy)

| Model | Thinking off | Thinking on (every 4th problem) |
|---|---:|---:|
| UD-Q3_K_XL | 154/164 | 39/41 |
| UD-IQ2_M | 154/164 | 39/41 |
| UD-IQ2_S | 151/164 | 39/41 |

Problem by problem with thinking off: IQ2_M and Q3 each solve 2 the other misses. IQ2_S solves 3 that Q3 misses and misses
6 that Q3 solves, which is too few to call a real difference. These are short, well-known problems, so the test can show
that a model is broken, not that it equals Q3 on long agent work. Speeds from this stage are not comparable: the CPU was
busy with other jobs.

### UD-IQ2_M at 128k (stage `fit`)

| Setting | Median tok/s | Tokens per round | Round ms | Experts in VRAM |
|---|---:|---:|---:|---:|
| 256 MiB reserve | 131.7 (3 runs) | 2.12 | 16.1 | 10,240 |
| 512 MiB reserve | 128.4 (2 runs; a third at 117.9 had a busy CPU) | 2.23 | 17.4 | 10,171 |

### Agent sessions: 20 projects, 3 planted bugs each, real tool calls (stage `agent`)

| Model | Projects solved | Bugs fixed | Failed calls | Tokens per project |
|---|---:|---:|---:|---:|
| UD-IQ2_M | 20/20 | 60/60 | 1 | 2,137 |
| UD-IQ2_S | 20/20 | 60/60 | 0 | 1,194 |
| UD-Q3_K_XL | 19/20 | 57/60 | 0 | 1,533 |

All three are near the ceiling, so this shows the 2-bit models handle tool work, not that they beat Q3. The planted bugs are
single-operator changes in short functions, and contexts stayed under 27k tokens.

### Tokens per round over many replies (`drafts.py`; the CPU was partly busy, so compare speeds with care)

| Model | Coding test | Agent sessions |
|---|---:|---:|
| UD-Q3_K_XL | 2.89, 155 t/s | 3.00, 172 t/s |
| UD-IQ2_S | 3.05, 203 t/s | 2.85, 195 t/s |
| UD-IQ2_M | 3.28, 228 t/s | 3.05, 206 t/s |

Corrected at 02:52: the agent column first read 160, 200 and 219 t/s, because the engine log also held the coding
replies. On agent sessions tokens per round is about the same for all three; the gain comes from shorter rounds.

### Agent sessions on an idle CPU (stage `atune`, one run each, 20 projects)

| Setting | Solved | Decode tok/s | Tokens per round | Round ms |
|---|---:|---:|---:|---:|
| UD-Q3_K_XL, production settings | 20/20 | 169.0 | 2.96 | 17.5 |
| UD-IQ2_M, 256 MiB reserve, spec 3 | 20/20 | 203.2 (+20%) | 3.02 | 14.8 |
| + lookup window 12 | 20/20 | 213.6 (+26%) | 3.45 | 16.2 |
| + spec 4 | 20/20 | 218.6 (+29%) | 3.65 | 16.7 |
| + spec 4 and lookup 12 | 20/20 | 211.5 (+25%) | 3.78 | 17.9 |
| + spec 2 | 20/20 | 192.8 (+14%) | 2.52 | 13.0 |

All five IQ2_M settings report the same scores and token counts, as expected of settings that only change speed.
Contexts stayed under 27k tokens, so stage `final` checks the winners at 128k before any is used.

Time per project barely changed (27.7 s for Q3, 27.0-28.4 s for IQ2_M): this test reads long fresh prompts and writes
short replies. Production is the other way round: over 5,583 logged replies, 144,646 s went on writing and 25,011 s on
reading prompts, so decode is 85% of the engine's time. The test engine also reads 8-16k prompts at about 1,150 tok/s
against 2,980 in production. Likely cause, not proven: it may lock only 8 MB, so the PLE table is not locked in RAM.

### Harness fault found at 03:52

The watchdog of stage `atune` woke 28 s after its stage ended, saw chat down for stage `recall`, killed that stage's
UD-IQ2_M engine and started chat. So the IQ2_M recall run has no result and is queued again. Q3's recall run (20/20 on
all three documents) is valid: chat had no model loaded. The watchdog now checks every 2 s and leaves other stages alone.
The retry at 04:22 failed the same way: stage `host` had loaded the old watchdog before the fix. Recall now runs after `final`.

### Power-saver and a busy CPU at 128k (stage `host`, 3 runs each, one fixed text)

| Model | Idle CPU, performance | Idle CPU, power-saver | Six busy processes |
|---|---:|---:|---:|
| UD-Q3_K_XL | 139.5 | 140.8 (139.6-140.9) | 110.5 (86.1-110.8) |
| UD-IQ2_M, 256 MiB reserve | 131.7 | 131.9 (131.7-131.9) | 131.8 (131.6-131.8) |

- Power-saver costs nothing on either model, so the machine can stay on it.
- A busy CPU costs Q3 21-38%. UD-IQ2_M does not slow down, because no expert work is left for the CPU. While something
  compiles, IQ2_M is about 19% faster than Q3 even on this text, where Q3 wins on an idle machine.

### UD-IQ2_M settings at 128k (stage `final`, 3 runs each, 256 MiB reserve, one fixed text)

| Setting | Median tok/s | Tokens per round | Round ms |
|---|---:|---:|---:|
| spec 3, k8v4 | 131.7 | 2.12 | 16.1 |
| lookup window 12 | 131.8 | 2.12 | 16.1 |
| spec 4 | 130.8 | 2.37 | 18.1 |
| spec 4 and lookup 12 | 130.8 | 2.37 | 18.1 |
| K/V format q4_0 | 175.2 | 2.94 | 16.8 |

The q4_0 result is not a speedup: its rounds are slower. The model took another path (it thought first; the k8v4 run
answered directly) and that text was easier to draft. This also shows how little one text says about speed.

The agent logs hold the same 133 replies under each setting, so those compare reply by reply against spec 3:
spec 4 is 8.0% faster (95% range 5.4-12.0%, faster on 28 of 29 long replies), lookup 12 5.3% (1.3-11.3%), both 4.5%
(0.4-10.5%), spec 2 4.9% slower.

### Recall at 100k tokens (stage `recall`)

UD-IQ2_M and Q3 each returned 20 of 20 hidden codes in all three documents (102k-105k tokens). Exact lookup only; it
does not test reasoning over a long context.

### Production switch, 04:55

| Setting | Before | Now |
|---|---|---|
| `MODEL_GGUF` | UD-Q3_K_XL | UD-IQ2_M |
| `VRAM_RESERVE_MIB` | 512 | 256 |
| `SPEC` | 3 | 4 |

Checked on the live service: chat, thinking, a tool call, an image, a 14k prompt (3 of 3 codes), a 105k prompt (20 of
20) and an image again after it. All 10,240 experts are on the GPU and the PLE table is locked in RAM. About 100 MiB of
VRAM is left with the desktop running. If other programs hold more VRAM when the model loads, fewer experts fit and
decode falls back to the slower mode.

Production read the 105k prompt in 27.0 s and the benchmark engine took 85.5 s for the same text. So prompt speeds from
this harness are not production speeds. The lock limit is the likely cause; the builds also differ.

**Roll back to Q3:** `cd ~/Projects/strata-avalanche && cp -p .env.q3-2026-12-25 .env && docker compose up -d strata`.
The learned expert profile from before the switch is `docker/strata-qwen4/data/run/qwen4-35b-learned-profile.q3-2026-12-25.bin`.

**The switch does not meet the speed rule set at the start** (10% faster than Q3 at 128k): on that one text UD-IQ2_M is 6%
slower. I went ahead because the text decides tokens per round, and the 20 agent projects are closer to live traffic. They
are short contexts, though: a speed gain on long, varied contexts is expected from the shorter rounds, not measured.

### Where the GPU time goes now (stage `trace`, UD-IQ2_M, 32k, spec 3; `trace_gaps.py`)

| | Untraced | Traced |
|---|---:|---:|
| Round | 17.3 ms | 18.4 ms |
| GPU idle between launches | 3.7-4.8 ms (inferred) | 4.8 ms (26.5%) |
| Launches per round | - | 1,282 |

- Nearly all idle time is about 1,260 gaps of about 3.6 us, one per launch. The engine's source gives a similar cost
  (~2.4 us per dependent kernel on gfx1201).
- Tracing added 1.1 ms per round. If all of that sits in the gaps, the real idle time is 3.7 ms (21%).
- Halving it would give about 12-16% more speed. So fewer launches is the best remaining lever (TODO task 10).
- UD-IQ2_M runs repeat within about 0.2%, against up to 15% for Q3 in the flags window. Switches that were "no clear win"
  on Q3 can now be measured, so stage `launch` tests 11 of them.

### Engine switches on UD-IQ2_M (stage `launch`, 32k, spec 4, 2 runs each, all outputs identical)

| Switch | Round ms | Speed against base |
|---|---:|---:|
| `STRATA_MMVF_ROWS=1` | 16.83, 16.82 | +2.2% |
| `STRATA_FUSE_CONVAB=1` | 17.02, 16.97 | +1.2% |
| `STRATA_LFUSE=1` | 17.05, 17.10 | +0.7% |
| `STRATA_ONE_TOKEN_COMMIT=1` | 17.07, 17.08 | +0.7% |
| `STRATA_EXPERT_V2=1` | 17.08, 17.09 | +0.7% |
| `STRATA_Q6_PACKED=1` | 17.08, 17.18 | +0.4% |
| `STRATA_PLE_BATCH=1` | 17.11, 17.26 | +0.1% |
| base | 17.11, 17.29 | |
| `STRATA_QFUSE=0` | 17.31, 17.30 | -0.6% |
| `STRATA_GDN_SPLIT=1` | 18.83, 17.45 | -5.2% |
| `STRATA_Q8_PACKED=1` | 18.39, 18.39 | -6.5% |
| `STRATA_SIDE_MIXER=1` | 31.13, 33.91 | -47% |

The base runs differ by 1%, so only `MMVF_ROWS` stands out alone. Stage `combo` tests the best ones together with 4
runs each. Stage `trace2` checks whether fewer launches really save the idle time: `LFUSE` gained less than expected.

### Switches combined (stage `combo`, 4 runs each, all outputs identical)

| Switches | Mean round ms (range) | Speed against base |
|---|---:|---:|
| base | 17.09 (17.05-17.12) | |
| `MMVF_ROWS` | 16.73 (16.68-16.84) | +2.1% |
| + `FUSE_CONVAB` | 16.70 (16.56-16.75) | +2.3% |
| + `LFUSE`, `ONE_TOKEN_COMMIT` | 16.87 (16.68-17.14) | +1.3% |
| all five, with `EXPERT_V2` | 16.65 (16.56-16.76) | +2.6% |

Only `MMVF_ROWS` clearly helps; the others are within its spread. It is live since 05:50. On production's own engine the
same 8 replies went from 194.3 to 200.0 and 200.6 t/s, word for word the same.

`LFUSE` removed no launches at all (stage `trace2`: 1,340 per round with and without). One half is written for models with
512 experts per layer, and this one has 256. The other half takes only Q8_0 weights, and most layers here are Q5_K. So
merging launches is still untested. `patches/avalanche-lfuse-256-experts-kquant-pair.patch` extends both; it is built in
`build-exp/`, a copy, and the fork is unchanged.

### Merging launches: the patched engine (stage `merge`, 3 runs each, all outputs identical)

| Variant (all with `MMVF_ROWS`) | Round ms | Speed against base |
|---|---:|---:|
| base | 16.81, 16.82, 16.87 | |
| gate merge only | 16.46, 16.43, 16.43 | +2.4% |
| pair merge only | 16.89, 17.08, 17.08 | -1.1% |
| both | 16.88, 16.69, 16.87 | +0.1% |

- Together they removed 119 of 1,340 launches and cut idle time by 0.44 ms in the trace.
- The pair kernel takes 14.4 us where the two it replaces take 6.6 us, so it stays off.
- A microbenchmark of near-empty dependent kernels gives 2.26 us per launch without a profiler (the trace shows 3.6). At
  ~1,220 launches that is about 2.8 ms, or 16% of a round, less than the 21-27% estimated above.
- 16 runtime settings (`HIP_FORCE_DEV_KERNARG`, `AMD_OPT_FLUSH`, graph scheduling and others) do not lower it.
- Not tried: dropping the cache refresh from each launch packet. Others report 2.1 to 1.2 us on RDNA4
  (codeberg.org/StillDeadcode/radiance/pulls/490), but a mistake there gives silently wrong results or a hung GPU.

### Kernel layouts (stage `layout`, gate merge on, 2 runs each)

The first round was disturbed by the kernel compacting memory (base 17.01, then 16.46 ms), so compare the lower values.

| Variant | Round ms | Output | Decision |
|---|---:|---|---|
| base | 17.01, 16.46 | | |
| `VERIFY_QDEDUP=1` | 17.89, 16.49 | same | no gain |
| `B6_MMVQ_ROWS=2` | 16.34, 16.33 | same | +0.7% here, but 0.6% slower live: reverted |
| `B6_MMVQ_ROWS=4` | 16.89, 16.38 | same | no clear gain |
| `B6_MMVQ_ROWS=8` | 17.00, 16.90 | same | slower |
| `RDNA_Q6K=1` | 16.41, 16.39 | differs | not worth a changed output |
| + `RDNA_KQ_ALL=1` | 16.67, 16.21 | differs | same |
| `GR_RDNA=1` | crashed twice | | **never use: GPU memory fault** |

The two crashes wrote GPU dumps of 16 GB each into the benchmark folder; deleted. systemd may still hold a 9.8 GB core dump
of its own (`coredumpctl list`), which it removes by itself in time. The GPU recovered and live speed is unchanged.

### Production image with the gate merge (07:12)

| Same 8 live replies | tok/s | Text hash |
|---|---:|---|
| old image | 199.2, 200.3 | aa5531824ccd |
| new image, `LFUSE=1 LFUSE_PAIR=0` | 203.2, 203.3, 203.5 | aa5531824ccd |

+1.8%. Chat, thinking, tool call, image, and 14k and 105k prompts (all 23 planted facts found) passed on the new image.

Rollback, in `~/Projects/strata-avalanche`: `docker tag strata-avalanche:before-lfuse-2026-12-25 strata-avalanche:local`, remove
`STRATA_LFUSE=1 STRATA_LFUSE_PAIR=0` from `.env`, then `docker compose up -d strata`.

### Live prompt reading, before and after the changes (07:21-07:31)

The 105k check took 32.8 s on the new image against 28.7 s at the IQ2_M switch, so three ~100k prompts were timed per setup (seconds):

| Setup | 104,863 tok | 102,397 tok | 104,072 tok |
|---|---|---|---|
| old image, no `MMVF_ROWS` | 31.1, 30.8 | 30.5, 30.4 | 31.0, 31.0 |
| old image, `MMVF_ROWS` | 30.7, 31.0 | 30.4, 30.4 | 31.0, 31.0 |
| new image | 30.9 | 30.4 | 31.0 |

No difference, so nothing was undone. The new image has one valid pass: its second hit the prompt cache, because the container was
not recreated between two identical setups. Why the first check was quicker (28.7 s) is not known.

### Decode at ~100k tokens over 18 replies (stage `long`, 08:17)

3 texts (C++, Python, prose; 101k-108k tokens) x 6 tasks, greedy, up to 700 tokens each, one run, all with `MMVF_ROWS`, without the gate merge.

| Setup | tok/s | Tokens per round | Round ms | Against Q3 (95% range) | Faster on |
|---|---:|---:|---:|---|---|
| Q3, spec 3 | 136.8 | 2.41 | 17.64 | | |
| IQ2_M, spec 4 (live) | 166.9 | 2.87 | 17.22 | +22.0% (17.0-27.8) | 18 of 18 |
| IQ2_M, spec 3 | 164.4 | 2.46 | 14.98 | +20.2% (16.4-24.3) | 18 of 18 |

- This replaces the one-text 128k comparison, on which IQ2_M had missed the preset 10% rule.
- Spec 4 against spec 3: +1.5% (-0.7 to +4.1), 9 of 18 each: no clear difference at this length. Spec 4 wins on edits and loses
  on lists and explanations. It stays, because it was 8% faster on the agent test.
- Speed only; reply quality was not scored here.

### Merging the top-k and expert-plan launches: correct, not faster (08:20)

One kernel for `router_top10` + `resident_plan`, checked against the two calls on 20,000 random cases (ties, NaN, missing experts): no
differences. Microbenchmark, 5 tokens: two calls 13.8 us, merged 14.3 us. The merged kernel has to run in one workgroup, which makes the
double-precision `exp` slower. With a float `exp` (not exact, timing only) it is 11.3 us, at best ~0.6% of a round. Dropped before any
full benchmark. The code stays in `build-exp` behind `STRATA_LFUSE_PLAN=1`, off by default, and is not in production.

The other launches are chains in which each kernel needs all of the previous one's output, so the same limit applies. Launch merging
stops here.

### Confidence cut-off for drafts (stage `minp`, agent sessions, same 133 replies)

| Setting | tok/s | Tokens per round | Round ms | Against live settings |
|---|---:|---:|---:|---:|
| spec 4, no cut-off (live, without the gate merge) | 219.6 | 3.63 | 16.51 | |
| spec 4, `--spec-min-p 0.5` | 214.6 | 3.31 | 15.41 | -2.3% |
| spec 6, 0.5 | 217.8 | 4.06 | 18.63 | -0.8% |
| spec 5, 0.3 (first 15 replies only) | | 4.31 | 19.60 | -13% |

Stopped at 08:52 with three settings left: the cut-off does not help here.

### Where a round's GPU time goes (trace, patched engine, 14.9 ms busy)

The draft layer scores the whole 248,320-token vocabulary three times a round: 1.37 ms, 9% of the busy time and the largest single item.
The engine can draft from a token subset and its own setup installs one, but the Qwen4 pack has none. Two ways tested in `dvquick`:

- `--mtp-draft-vocab prompts/draft_vocab_qwen4.bin`: 43,927 tokens (the shipped English and code list, plus tokens seen 3+ times in
  1.9M tokens of local source code and docs). Covers 98.3-99.2% of the model's benchmark replies. Costs ~50 MB of VRAM.
- `STRATA_MTP_HEAD_PREFIX=N` (new, in `build-exp`): only the first N rows of the main head, no extra VRAM. 98,304 rows cover 99.9%,
  65,536 cover 97.8%.

### Results: drafting over fewer tokens (stage `dvquick`, 32k fixed text, 2 runs each, outputs identical)

| Variant | Round ms | Drafting ms | Drafts accepted | tok/s |
|---|---:|---:|---:|---:|
| all 248,320 tokens | 16.62, 16.43 | 3.47 | 0.670 | 180.1, 182.2 |
| first 98,304 | 15.73, 16.40 | 2.62 | 0.670 | 190.3, 182.6 |
| first 65,536 | 15.75, 15.54 | 2.45 | 0.633 | 183.6, 186.2 |
| **Qwen4 list, 43,927** | **15.34, 15.35** | **2.32** | 0.658 | **193.0, 192.9** |

Live, same 8 replies: 202.3, 202.5 -> 211.6, 212.2, 211.9 tok/s (**+4.7%**), text hash unchanged (aa5531824ccd). All 10,240 experts still fit;
88 MiB of VRAM free instead of 137. Chat, thinking, tool call, image and long prompts pass.

A 105k prompt took 56-100 s during these checks, with and without the list. Cause: the 60 GB model download on the same drive as the
model. With the download paused it took 30.7 s with the list, as before.

The list is in `docker/strata-qwen4/data/draft/`. Undo: delete the `EXTRA_ARGS` line from `strata-avalanche/.env`, `docker compose up -d strata`.
It holds English and code tokens. Text in other scripts (Chinese, Cyrillic, Arabic) would draft worse and run slower, not differently.

### Kernel shapes against Qwen4's matrices (09:25)

Data read per launch over the traced time: expert gate/up and down run at about 530-590 GB/s, close to the card's memory limit, so better
code cannot gain much there. The small kernels are far below it:

- Shared expert `down` (512 -> 2048, 0.72 MB): 17.8 us, 40 GB/s. The generic kernel starts four waves per block, but a 512-wide row gives
  work to one. New single-wave kernel (`STRATA_MMVQ_ONEWAVE=2`, in `build-exp`): 9.75 -> 5.07 us in a microbenchmark, bitwise the same.
- Every lane swap in the engine's warp sums compiled to `ds_bpermute_b32`, a trip through shared memory (87,000 in three kernel files). It
  comes from one function in `hip_compat/intrinsics.hpp`. Changed to register swaps (DPP `row_xmask`, `permlanex16`) for the constant
  distances that all butterflies use: 16,057 -> 696 in `fused_gr`. Same values move, so results should stay bitwise the same; being tested.

### Single-wave kernel in the full engine (stage `onewave`, 32k fixed text, 2 runs each, outputs identical)

| Variant | Round ms | tok/s | Against base |
|---|---:|---:|---:|
| base (token list on) | 15.43, 15.67 | 191.8, 188.9 | |
| **2 rows per block** | 14.94, 15.07 | 198.2, 196.3 | **+3.6%** |
| 4 rows per block | 15.02, 15.14 | 197.0, 195.5 | +3.1% |

### Register lane swaps: kernel timings alone (one run per build, full-engine result to follow)

| Matrix, columns | Before us | After us |
|---|---:|---:|
| attention output, 4 | 19.38 | 13.47 |
| attention query, 4 | 24.43 | 22.17 |
| attention query, 1 | 18.05 | 16.61 |
| qkv gate, 1 | 22.04 | 20.57 |
| hyper-connection up, 1 | 9.32 | 8.78 |
| qkv gate, 4 | 41.60 | 43.33 |
| hyper-connection up, 4 | 18.37 | 18.89 |

The rest moved by less than 0.4 us. This comparison did not check outputs between the two builds; stage `dpp` does, on the generated text.

Draft layer: in the trace its attention takes about 164 + 28 us for one step on the 32k text, and it looks back 32,768 tokens by default.
Stage `mtpwin` tests 16k, 8k, 4k and 2k. This can change how many drafts are accepted, but not which text is produced.

### Register lane swaps in the full engine, first two pairs (stage `dpp`, outputs identical)

| Pair | Before ms | After ms | Difference |
|---|---:|---:|---:|
| 1 | 14.96 | 14.63 | +2.3% |
| 2 | 16.66 | 16.12 | +3.3% |

Pair 2 was about 10% slower on both engines. The after run overlapped the Q8 checksum; the before run had a quiet CPU, so its slowness is
unexplained. Not enough to decide: three more pairs queued.

### Odd launch times at some matrix sizes (one sweep, cause unknown)

Single-column Q8_0 with 2,048 inputs: 448 rows 3.53 us, 512 rows 15.65 us, 576 rows 4.09 us. Several other sizes also sit near 15.6 us
(Q5_K 512 rows; four columns at 1,024 rows). The draft layer launches 512-row matrices several times per step. Finer sweep queued.

### Draft look-back (stage `mtpwin`, one run each, one text per length, outputs identical to the default at each length)

| Look-back | 32k: round ms, drafting ms, accepted, tok/s | 128k: round ms, drafting ms, accepted, tok/s |
|---|---|---|
| 32,768 (default) | 14.85, 2.32, 0.658, 199.2 | 18.73, 2.32, 0.461, 126.5 |
| 16,384 | 14.68, 2.08, 0.633, 197.1 | 15.89, 2.07, 0.457, 148.5 |
| 8,192 | 14.52, 1.97, 0.614, 194.8 | 15.80, 1.97, 0.461, 150.0 |
| 4,096 | 14.71, 1.89, 0.622, 194.4 | 15.86, 1.88, 0.426, 142.8 |
| 2,048 | 15.63, 1.85, 0.613, 179.1 | 15.60, 1.84, 0.412, 142.7 |

At 32k the default is fastest: cheaper drafting is cancelled by worse guesses. At 128k the default's round is about 3 ms slower than the
rest, but drafting explains only 0.3 ms, so that run is suspect (as is `DP_I2M_32k_base_r2`; the CPU was quiet both times). Repeating.

### Register lane swaps, final (stage `dpp`, 5 pairs, all outputs identical)

| Pair | Before ms | After ms | Difference |
|---|---:|---:|---:|
| 1 | 14.96 | 14.63 | +2.3% |
| 2 (disturbed) | 16.66 | 16.12 | +3.3% |
| 3 | 14.88 | 14.61 | +1.8% |
| 4 | 15.18 | 14.61 | +3.9% |
| 5 | 14.85 | 14.66 | +1.3% |

Mean of the four clean pairs: 14.97 -> 14.63 ms (+2.3%). Includes the single-wave kernel on both sides.

### Slow launch sizes: finer sweep (each size timed twice, second time in reverse order; both agree)

| Kernel | Just below | At the size | Just above |
|---|---:|---:|---:|
| Q8_0, 1 column, 512 rows | 3.6 (504) | 15.6 | 3.9 (513) |
| Q8_0, 1 column, 1,024 rows | 4.5 (1000) | 17.6 | 4.7 (1025) |
| Q8_0, 1 column, 2,048 rows | n/a | 17.8 | 7.4 (2049) |
| Q5_K, 1 column, 512 rows | 3.9 (504) | 15.7 | 3.9 (513) |
| Q8_0 and Q5_K, 4 columns, 1,024 rows | 6.1-7.4 (1000) | 15.6 | 6.2-7.5 (1025) |

Times in us. The slow sizes round up to a multiple of 128 workgroups, but not every such size is slow, and I do not know the hardware reason.
In the 32k trace the shared expert's merged gate + up launch (512 workgroups, 40 per round) takes 14.2 us. The live setup runs that merge
switched off (`STRATA_LFUSE_PAIR=0`), so the merge deserves a second look with the fix.

New switch `STRATA_GRID_PAD=1` (in `build-exp`): one extra workgroup at such sizes. The kernels check each row against the row count, so
it should read and write nothing; the micro-benchmark checks bits and guard words before the engine test (stage `pad`).

### What "stock" means in stage `dvocab`

The Avalanche fork already holds tuning for this card, so its engine is not stock. The stage now uses original Strata (781d7d55) with only
`0001-qwen4-engine.patch`, which adds Qwen4 support.

### Draft look-back at 128k, repeated (stage `mtpwin2`, outputs identical)

| Look-back | Round ms | tok/s |
|---|---:|---:|
| 32,768 (default) | 15.92, 15.85 | 148.9, 149.6 |
| 8,192 | 16.69, 15.50 | 142.0, 152.9 |

The default's 18.73 ms in the first pass was a disturbed run, not a real cost. A shorter look-back saves 0.35 ms of drafting on this text and
loses more than that in worse guesses at 32k, so the default stays. Runs that are 5-18% slow for no visible reason have now appeared several
times today with a quiet CPU; `gpu_log.py` records clocks, power and temperatures from here on to find out why.

### Extra workgroup (`STRATA_GRID_PAD=1`)

Alone, every kernel is bitwise the same and nothing is written past the end. Launches at a slow size drop from about 15.6 us to 3.6-7.2 us
(Q6_K 4,096 x 1,024, four columns: 15.7 -> 11.1); most others are unchanged. In the full engine (stage `pad`, 512 tokens, outputs identical):

| Variant | Round ms (3 runs) | Mean vs base |
|---|---|---:|
| base | 14.63, 14.78, 15.33 | |
| extra workgroup | 15.57, 14.44, 14.87 | -0.3% |
| extra workgroup + shared-expert merge (`STRATA_LFUSE_PAIR=1`) | 14.85, 14.19, 14.38 | +3.0% |

Runs of one variant differ by up to 8%, so this does not decide it. These runs time only about 2.5 s of generation. In the slow runs the
card was less busy and at a lower clock in the sampled window; power, temperature and memory clock look normal, and CPU clock does not
follow run speed. Cause still unknown. Stage `pad2` repeats the test with 2,048 tokens.

### Extra workgroup, repeated with 2,048 tokens (stage `pad2`, outputs identical)

| Variant | Round ms (3 runs) | tok/s | Mean vs base |
|---|---|---|---:|
| base | 14.16, 14.53, 14.42 | 200.6, 195.5, 197.2 | |
| extra workgroup | 14.03, 14.13, 14.01 | 202.5, 201.1, 202.8 | +2.2% |
| **extra workgroup + shared-expert merge** | 13.87, 13.86, 13.90 | 204.7, 205.0, 204.4 | **+3.6%** |

The ranges do not overlap. Longer generation also cut the spread between runs, so later speed stages should use it.

### Next production image

`strata-avalanche/patches/0005-gfx1201-small-launches.patch` (uncommitted) holds the single-wave kernel, the register lane swaps and the
extra workgroup, and nothing from the experiments that were dropped. It applies cleanly after patches 0001, 0003 and 0004, and the two files
it changes then equal the tested source. Switches for `.env`: `STRATA_MMVQ_ONEWAVE=2 STRATA_GRID_PAD=1`, and `STRATA_LFUSE_PAIR=1` instead of 0.
The image is built while the quality exam runs, under the tag `small-launches`, so the live tag is untouched until it passes the checks.

### Next image against the live setup, 10 agent sessions each (stage `dvocab`, one pass)

63 replies each, all the same length; both solved 10 of 10 tasks. Per reply, 58 of 63 were faster on the next
image; the median reply took 0.90x the round time (about +10%). But five replies stalled on the new setup, two of them badly (+0.8 s and
+1.9 s), so the total is only 256.3 -> 263.8 tok/s (+2.9%). Without those five replies: 256.3 -> 279.3 tok/s (+9.0%).

The stalls have no known cause and I cannot yet say that the new build does not produce them. One 0.3 s stall in a 2.5 s benchmark
would look like the unexplained 5-18% slow runs seen all morning. Two more passes of both setups are queued, then a search for the cause.
The next image does not go live until this is settled.

Both original-Strata runs failed to start: speculative decoding needs an expert profile and I had removed it. Redone from what Strata's own
setup writes for this card (neutral profile, int8 K/V with a 32,768 window, default reserve, spec 4, cut-off 0.5, the model's own output
layer), plus `stockfit`: original Strata with production's flags but no switches, to separate settings from code.

### Cause of the stalls: the driver pauses the GPU when Linux moves shared memory

The engine keeps 8.82 GiB of experts and 1 GiB of K/V in RAM that the card can read. As far as I can tell the runtime takes this as ordinary
Linux memory (userptr). When Linux moves such pages, the driver stops every GPU queue of the process. The engine logs it:

| Session (10 tasks, about 4 min) | Pauses logged | Total |
|---|---:|---:|
| live setup | 12 | 13.9 s |
| next image | 17 | 10.5 s |

The two worst stalled replies match it: +807 ms with an 848 ms pause, +1,918 ms with a 1,989 ms pause. The live setup pauses as much; there
more of it fell outside token generation. So the new kernels did not cause the stalls. The pause also fits the random slow benchmark runs, but those
outputs do not record it, so that part is inference. The machine is short of free RAM (24 GiB in compressed swap), which makes Linux move
pages more often.

Fix to test: `HSA_USERPTR_FOR_PAGED_MEM=0` (setting `gtt`), which should give driver-owned memory that Linux cannot move. No engine change.

### Quality exam (stage `exam`; MMLU-Pro: 1,200 questions, answer at once without thinking; MATH: 150 level 4-5 problems with thinking)

| Model | MMLU-Pro | MATH |
|---|---:|---:|
| IQ2_M (in use) | 649 / 1,200 (54.1%) | 136 / 150 (90.7%) |
| Q3 | 656 / 1,200 (54.7%) | 134 / 150 (89.3%) |
| Q4 | 640 / 1,200 (53.3%) | 135 / 150 (90.0%) |

On the same MMLU-Pro questions, 80 were right only on IQ2_M and 87 only on Q3: Q3 is ahead by 0.6 points, 95% interval -1.5 to +2.7, p = 0.64.
So no measurable loss from Q3 to IQ2_M here, and a loss above about 2.7 points is unlikely. Whether both lost something against the original
model needs Q4 and Q8. MATH: 4 right only on IQ2_M, 2 only on Q3, p = 0.69.

### Paused at 11:43 on Tony's request, until the Beyond the Fissure video is finished

Resume in this order (all from `benchmarks/long-context-2026-12-22/`):

1. `python3 gpu_log.py gpu_log_2026-12-25.csv 10` in the background.
2. `AGENT_TASKS=10 python3 -u run_clean.py stock > stock_launch.log 2>&1`: pause fix (`gtt`), next image, live setup, original Strata; about 30 min.
   Then `show_agent.py I2M+dv44 I2M+dv44.b I2M+new I2M+new.b I2M+gtt I2M+gtt.b I2M+stock I2M+stockfit`.
3. If the pause fix holds: check image `strata-avalanche:small-launches` (same text, tools, images, long prompts), then make it live.
4. `python3 -u run_clean.py exam > exam_launch.log 2>&1`: only Q4 is left. Then a timed sample on Q8.

### Live setup, next image, pause fix and original Strata (stage `stock`, 10 agent sessions each, 16:47-17:16, all solved 10 of 10)

| Setup | tok/s | Median round ms | All sessions s | Driver pauses |
|---|---:|---:|---:|---|
| **next image** (`new.b`) | **282.0** | 13.34 | 208 | 0 |
| next image + driver-owned memory (`gtt`) | 281.9 | 13.34 | 215 | 4, 0.6 s |
| the same, second pass (`gtt.b`) | 281.7 | 13.32 | 216 | 0 |
| live until 17:18 (`dv44.b`) | 256.5 | 14.68 | 223 | 0 |
| original Strata, production's flags (`stockfit`) | 165.1 | 18.90 | 340 | 0 |
| original Strata, its own setup's settings (`stock`) | 150.9 | 19.35 | 384 | 3, 1.3 s |

- Next image against live: +10.0%, same reply lengths. This replaces the +2.9% of the morning pass, which driver pauses distorted.
- Pause fix: not decided. With 40 GiB of RAM free there were no pauses to prevent in the runs without it, and one run with it still had four.
  Not adopted. Free RAM looks like the real lever (14 GiB free this morning: 10-14 s of pauses; 40 GiB now: about none).
- Original Strata wrote different replies (86-92 against 63), so tok/s there mixes engine speed with different text and different draft
  acceptance. Round time is the fairer figure: 19.35 against 13.34 ms. Stage `stockfix` compares on one fixed text.

### New image live at 17:18

`strata-avalanche:small-launches` (085a256faa24) with `STRATA_MMVQ_ONEWAVE=2 STRATA_GRID_PAD=1 STRATA_LFUSE_PAIR=1`. Eight live replies: 211.6 ->
228.4 tok/s (+7.9%), text hash unchanged (aa5531824ccd). Chat, thinking, tool call, image, 14k and 105k prompts (23 of 23 facts) pass.
Rollback: `docker tag strata-avalanche:lfuse strata-avalanche:local`, in `.env` set `STRATA_LFUSE_PAIR=0` and drop the two new switches, `docker compose up -d strata`.

### Original Strata on one fixed text (stage `stockfix`, 32k prompt, 2,048 tokens, 2 runs each)

| Setup | tok/s | Mean | Against its own setup | Tokens per round | Prompt tok/s |
|---|---|---:|---:|---:|---:|
| **live image** | 202.5, 205.1 | 203.8 | **1.50x** | 2.84 | 1,258 |
| live until 17:18 | 186.9, 189.9 | 188.4 | 1.38x | 2.84 | 1,248 |
| original Strata, production's flags | 145.3, 140.6 | 143.0 | 1.05x | 2.86 | 1,254 |
| original Strata, its own setup's settings | 135.7, 136.4 | 136.1 | 1.00x | 2.77 | 1,362 |

Tokens per round are close, so this is mostly engine speed. Original Strata as set up reads the prompt about 8% faster than we do; not yet
explained. The runs named original Strata do not use the switches and the draft token list that original Strata also offers but leaves
off, so the split between settings and new code is still open: stage `stockmax`.

### Quality exam with Q4 (18:08)

Against Q4 on the same questions: IQ2_M +0.8 points on MMLU-Pro (95% -1.3 to +2.8) and +0.7 on MATH (-2.8 to +4.1); Q3 +1.3 (-0.7 to +3.4)
and -0.7 (-4.6 to +3.3). No difference is outside chance. The three quants score alike; the Q8_0 reference is running.

### Next engine idea: prompt reading (1,362 against 1,254 tok/s at 32k)

The logs show one difference in the prompt path: with int8 K/V the attention gate runs inside the attention kernel, and with our `k8v4` K/V
it does not. The source excludes it (`prefill/prefill.cpp:5542`, `!st.kv_hybrid`). int8 K/V is not the way out, because it takes the room of
347 experts. Extending the fused gate to `k8v4` could win back part of the 8%. Not tested, and other settings differ between the two runs too.

### Quality against Q8_0 (stage `examref`, 877 MMLU-Pro questions in one hour, random order)

| Model | Engine | Same 877 questions | Against Q8_0 (95%) |
|---|---|---:|---|
| Q8_0 | llama.cpp | 52.1% | |
| Q4 | Strata | 51.9% | -0.2 (-2.3 to +1.9) |
| Q3 | Strata | 54.0% | +1.9 (-0.3 to +4.2) |
| **IQ2_M (in use)** | Strata | 52.6% | +0.5 (-1.9 to +2.8) |

No measurable loss for any of them; a loss above about 2 points for IQ2_M is unlikely on this test. Short answers without thinking only. Q8_0
ran on another engine, so the control (IQ2_M on llama.cpp) still matters; its first try failed on a container name and is queued again.

### How much is tuning, how much is new code (stages `stockfix` and `stockmax`, fixed 32k text, 2,048 tokens)

| Setup | Runs | tok/s | Step |
|---|---:|---:|---:|
| original Strata, its own setup's settings | 2 | 136.1 | |
| + production's basic flags | 2 | 143.0 | +5% |
| + every switch we use that it already has, and the draft token list | 2 | 186.0 | +30% |
| **live image**: + new kernel code | 4 | **203.0** | **+9%** |

So of the 67 tok/s over original Strata, about 50 (three quarters) is tuning of options that original Strata contains but its setup leaves off,
and about 17 (one quarter) is code it does not have. The token list itself was made here. "+9%" also contains the fork's older kernel changes.

Text: all our runs and original Strata with production's flags give the same 2,048 tokens. Only original Strata with its own settings
differs (from token 18; other K/V format and output layer). The number of rounds varies by one or two between identical runs, old builds included.

### Control: IQ2_M on llama.cpp (19:21)

Same 877 questions, same engine as Q8_0: IQ2_M 453, Q8_0 457: -0.5 points (95% -2.8 to +1.9). All 1,200: 634 on llama.cpp, 649 on Strata, +1.2
points for Strata (-0.3 to +2.8), within chance. So the engine change does not hide a loss.

What the scores do not show: IQ2_M and Q8_0 pick the same letter on only 71% of questions (the two engines agree with each other on 85% with
the same IQ2_M file). Compression does change individual answers; right and wrong changes cancel out on this test. About 14% of replies in every
setup contain no letter in the 8 tokens allowed and count as wrong, which lowers all scores alike.

### Correction: current Strata already has part of this (19:35)

"Original Strata" in every table here is the version we build from (781d7d55). Main is 2,938 commits ahead (v0.2.42), and was not measured.

| Our change | In current Strata |
|---|---|
| Extra workgroup, `STRATA_GRID_PAD=1` | Shipped in v0.2.37 (PR #2492, same switch name, same finding). Off by default in the PR. |
| Gate merge for 256 experts | Present in `verify.cpp` for the Qwen4 shape. |
| Register lane swaps | `hip_compat/intrinsics.hpp` still uses `__shfl_xor`. PR #9520 did it for gfx11 only, never run on a card, closed in a backlog cleanup with an invitation to send a fresh one. |
| Single-wave kernel for 512-wide rows | Not found under that form, but there are many new R9700 (gfx1201) kernels that may cover it. |
| Driver pauses | Known: issue #5949 has a full recipe for all experts in VRAM, incl. `STRATA_ARENA_PIN_GIB=none` and `GPU_PINNED_MIN_XFER_SIZE=1048576`. |

So "new code original Strata does not have" holds only against our old base. Do not use 1.5x as a claim against current Strata.

### Four drafts a round instead of three (stage `spec5`, 10 tasks, all solved in every run)

| Drafts | tok/s | ms/round (median) | Tokens per round | Driver pauses |
|---|---:|---:|---:|---|
| 3 | 282.0 / 259.9 | 13.34 / 13.72 | 3.89 / 3.68 | 0 s / 6.7 s |
| 4 | 234.4 / 276.5 | 14.92 / 14.90 | 4.41 / 4.39 | 24.6 s / 18.1 s |

Undecided: more tokens per round, but longer rounds. Taking the faster of the two runs for each reply gives 282 against 286 tok/s (+1%). The pauses
are larger than the effect. They came back with 17 GiB of RAM free (43 GiB available, the rest page cache), so free RAM matters, not available RAM.

### Current Strata (v0.2.42, official RX 9070 package) against ours (stage `now`, fixed 32k text, 2,048 tokens, 2 runs each)

| Setup | Prompt tok/s | Decode tok/s | ms/round | Experts in VRAM |
|---|---:|---:|---:|---:|
| **Our live image** | 1,155 / 1,255 | 200.9 / 205.4 | 14.14 / 13.83 | 10,240 |
| v0.2.42, settings as in `stock` | 4,830 / 4,943 | 139.9 / 143.2 | 19.86 / 18.91 | 9,160 |
| v0.2.42 with all our settings | 3,168 / 2,945 | 155.0 / 155.0 | 18.64 / 18.72 | 9,622 / 9,615 |

Prompt reading is ~4x faster there. Decode is slower; the likely cause is the ~600 or more experts that no longer fit: packed copies of 50 matrices
(+452 MiB, `STRATA_Q8_PACKED/Q6_PACKED/Q45_PACKED=0` should stop them) and 512 instead of 256 MiB held for late allocations. The matrix-core
prompt kernels change values slightly: its text differs from ours and between repeats, so quality has to be measured again.
The workgroup stall is a known hardware behaviour (ROCm legacy-rocm-build#6689): launches at or just below a multiple of 2,048 waves.

### v0.2.42 built here, with our kernels (stages `nowfit`, `src42`, `sw42`; fixed 32k text, 2,048 tokens, every expert in VRAM)

| Build | Prompt tok/s | Decode tok/s | ms/round |
|---|---:|---:|---:|
| Live image | 1,155-1,260 | 201-206 | 13.8 |
| Official package, packed copies off | 3,115 / 3,199 | 171.0 / 171.3 | 17.5 |
| Built here (ROCm 7.17), plain | 2,579 / 2,575 | 198.7 / 200.3 | 15.3 |
| + our kernels (`strata-42ours`) | 2,794-3,008 | 195-196 | 14.9 |
| + `STRATA_HIP_FAST_DEC=0` | 2,802 | 197.9 / 196.3 | 14.4 |
| + also `GDN_SPLIT=0` and the older choices (`oldset`) | 3,161 | 201.0 | 14.1 |

ms/round is the measure to use: the text changes between setups, and with it the accepted drafts. Our kernels: lane swaps, single-wave kernel,
shared-expert pair for K-quants. One at a time: `GDN_SPLIT=0` -1.9%; `EXPERT_V2`, `EXPERT_V2K`, `ATTN_V3`, `SELECT_LONG`, `ATTN_LANECELL`: no effect.
The hipBLASLt tuning table is only used by the official package (it is for library version 100200).

### Prompt speed on v0.2.42 with our kernels (stages `rd42`, `ck42`; 32k text, all experts in VRAM)

| Setting | Prompt tok/s | ms/round |
|---|---:|---:|
| `k8v4` K/V, 32,768 cells in VRAM | 2,995 / 2,999 | 14.13 / 14.09 |
| `int8`, 24,576 cells | 3,787 | 14.04 |
| `int8`, 16,384 cells | 3,970 | 14.23 |
| `int8`, 24,576, chunk 32k (1,024 tokens) | 3,640 / 3,949 | 14.47 / 14.46 |
| same, chunk 16k | 3,945 | 14.23 |
| same, chunk 16k with the 100500 tuning table | 3,938 | 14.22 |
| same, chunk 8k / 4k | 3,777 / 3,504 | 14.22 / 14.22 |

`k8v4` misses the fused attention gate and needs an extra rotation of V. The six `ck42` runs gave the same text.

### The older ROCm maths libraries, and agent sessions on v0.2.42 (stages `lib42`, `lt42`, `ag42`, `ag42lt`, `q42`)

Same engine (`strata-42ours`), 32k prompt, 1,024 tokens:

| Libraries | Prompt tok/s | ms/round |
|---|---:|---:|
| ROCm 7.17 | 3,946 / 3,944 | 14.19 / 14.22 |
| all of the official package's ROCm (7.10) | 5,253 | 14.55 |
| only its hipBLASLt | 3,945 / 3,937 | 14.21 / 14.27 |
| **its rocBLAS + hipBLAS + hipBLASLt** | **5,676** | **14.30** |

Agent sessions, 10 tasks, all solved each time: live image 208 / 223 s; v0.2.42 166 / 174 s; v0.2.42 with the 7.10 maths libraries 133 s
(62 replies instead of 69, so part of that is a different path). Prompt reading 1,113 / 1,062, 2,947 / 2,953 and 3,893 tok/s. No driver pauses on v0.2.42.

KL from Q4 on 4,995 positions: live engine 0.1506, v0.2.42 0.1516, top-1 agreement 86.9% and 86.6%. This test does not use the batched prompt path: it gave
the same bits with both library sets. The exams (stage `ex42`) have to judge the prompt path.

### Exams on v0.2.42 (stage `ex42`, int8 K/V, 7.10 maths libraries, same questions as before)

MMLU-Pro 641/1,200 (53.4%) against 649 for the old engine (-0.7 points, 95% -2.1 to +0.8) and 640 for Q4; MATH 135/150 against 136 and 135. No measurable loss.

### Correction: prompt speed of the old live container (21:17)

All prompt speeds of the old engine in tonight's stages (1,155-1,260 tok/s at 32k, and ~1,090 in the agent sessions) were measured on this machine's own ROCm 7.17.
The live container ships 7.13, and its log shows 2,900 (14k) and 3,400-3,900 tok/s (105k). So the "3 to 5 times faster" of v0.2.42 is a
benchmark artefact. Container against container, same documents: 13,718 tokens 4.7 -> 3.0 s, 104,939 tokens 26.8 -> 21.1 s.
Also doubtful for the same reason: "prompt reading: original 1,362 against ours 1,258" and the agent session totals (208 / 223 s against 133-174 s).
Decode was not affected much: 228 tok/s live against 224-226 for the new image. Stage `live3` (`live_eval.py`) repeats the comparison on the real containers.

### Real containers side by side (stage `live3`, `live_eval.py`)

| | Previous (`small-launches`) | v0.2.42, 7.10 maths libraries | v0.2.42, the container's own (7.13) |
|---|---:|---:|---:|
| 8 replies, tok/s (ms/round) | 225.1 (12.83) | 228.5 (12.70) | 227.2 (12.78) |
| 13,718-token document read | 4.8 s | 3.0 s | 2.8 s |
| 104,939-token document read | 30.9 s | 19.7 s | 19.9 s |
| 10 coding tasks: read / write | 70.0 / 129.0 s | 31.9 / 53.2 and 29.5 / 53.1 s | 30.6 / 83.9 s |
| tokens written, tasks solved | 29,052, 10/10 | 12,900, 10/10 | 22,361, 10/10 |

Reading is 1.55 to 2.3 times faster; writing speed per round is the same. The writing time in the tasks follows the number of tokens, which differs by luck between setups.
About 147 s per session is the test's own sandbox, the same in every run.

### Trace of v0.2.42 while it writes (stage `tr42`)

1,272 launches a round (1,340 on the old engine). Kernels run 12.1 ms a round; the traced gaps add 5.1 ms, mostly 2-5 us after each launch. Without the
tracer a round takes 14.1 ms, so the real gaps are nearer 2 ms, about 1.6 us each. Fewer launches is therefore worth percents, not tens of percents.

`STRATA_LFUSE=1` does not merge the shared expert's gate here: 0 merged launches in the trace. The merge exists only for the 512-expert router; Qwen4 has 256.
Two ways round it, both under test:

- `STRATA_Q4_ARCH=1` (Strata's own switch, off on this card): router and plan in one launch, gate included. Rounds the routing weights differently.
- `STRATA_ROUTE_GATE=1` (ours, new, binary `strata-42gate`): the gate rides in the router's launch, the combine applies it. Meant to give the same values.

Also queued in `gr42`: `STRATA_GR_DOWN_RPW` and `STRATA_GR_Q32_G`, the block sizes of the gated residual pair (1.4 ms a round).

### Fewer launches (stages `gr42`, `gate42`; 32k, spec 4)

`gate42`, 2,048 tokens a run, binary `strata-42gate`:

| Setting | Round ms | Speed | Text |
|---|---:|---:|---|
| base | 13.99, 13.94 | | |
| `STRATA_ROUTE_GATE=1` (ours) | 13.69, 13.69 | +2.0% | same as base |
| `STRATA_Q4_ARCH=1` | 13.57 | +2.9% | differs (rounding of the routing weights) |

`gr42`, 1,024 tokens a run: `GR_DOWN_RPW=2`, `GR_Q32_G=4` and both together 0.1-0.2%; `GR_DOWN_RPW=1`, `GR_Q32_G=1` or `8`, `GR_RDNA=1` 1.0-1.1%. None counts as a gain:
drafting takes either 2.02-2.04 or about 2.20 ms a round from run to run, in both groups of settings, and the faster group is exactly the runs that drew 2.0 ms.
`Q4_ARCH` with `Q4_ARCH_EXACT=1` (14.10, same text) also drew 2.0 ms, so it is no clear gain either.
What decides between the two is open; it is worth about 1%.

### Stages `arch42` and `st42` (round without drafting, 2,048 tokens a run)

| Setting | ms | Text |
|---|---:|---|
| live engine | 11.97, 11.91 | |
| gate merge | 11.66, 11.66, 11.66, 11.69, 11.69, 11.71 | same |
| gate merge + `FUSE_CONVAB=1` | 11.62, 11.63 | same |
| gate merge + `ONE_TOKEN_COMMIT=1` | 11.67 | same |
| gate merge + `SH_STREAM=1` | 25.65, 25.75 | same |
| `Q4_ARCH=1` | 11.39, 11.45, 11.44 | differs |
| `Q4_ARCH=1` + gate merge | 11.38, 11.35 | differs |

`SH_STREAM` (shared expert on a second queue) doubles the round, as `SIDE_MIXER` did: work on two queues is not usable on this card.

### Exams of `v42n` (stage `ex42n`, v0.2.42 + `Q4_ARCH`, `ROUTE_GATE`, `FUSE_CONVAB`)

MMLU-Pro 638/1,200 (53.2%): -0.9 points against the engine of 2026-12-25 17:18 (95% -2.4 to +0.6), -0.2 against Q4 (-2.3 to +1.9). The live v0.2.42 scored 642.
MATH 135/150 (90.0%): live 134, old engine 136, Q4 135. No measurable loss.

### Stage `b642`: matrix-product rows and the duplicated step (32k, one document, all texts identical, `a6dc4e`)

| Variant | rest, ms/round (two runs) | Decision |
|---|---|---|
| `n` (candidate as examined) | 11.32, 11.32 | reference |
| + `STRATA_VERIFY_QDEDUP=1` | 11.23, 11.21 | **adopt** |
| `STRATA_B6_MMVQ_ROWS=2`, stall fix | 11.38, 11.38 | reject |
| `STRATA_B6_MMVQ_ROWS=4`, stall fix | 11.45 (one run) | reject |

The `B6` edits are out of the production patch again.

### Stage `df42`: DFlash2 drafter instead of the MTP layer (32k, one document, one run each)

Pack made with `tools/dflash2_pack.py --q4_0` from the RadixArk weights (405 MB); it uses 461 MiB of VRAM and fits with all 10,240 experts, because the MTP layer is not loaded.
The reference is `dedup` above: 2.01-2.18 ms drafting, 13.22-13.41 ms/round, 210.7-213.7 tok/s. The text differs from the MTP runs (`71926c`), so tok/s is only a hint.

| Window, confidence | drafting | ms/round | tokens/round | tok/s |
|---|---|---|---|---|
| 4, 0 | 1.55 | 12.99 | 2.73 | 210.2 |
| 5, 0.35 | 1.57 | 12.52 | 2.72 | 216.9 |
| 6, 0.35 | 1.58 | 12.85 | 2.88 | 223.8 |
| 6, 0.50 | 1.57 | 12.17 | 2.65 | 217.4 |
| 8, 0.35 | 1.60 | 13.40 | 2.98 | 222.1 |

About +5% at best on one document. Next: `dr42` (`drafter_eval.py`), seven kinds of text, two prompts each.

### `v0.2.42n` live (2026-12-26 00:22)

Live container, same prompts, greedy: 224.x -> 239.6 / 240.7 tok/s (`ab.py`), fixed replies 226.9 -> 239.6 (`live_eval.py`), 12.79 -> 12.04 ms/round.
Coding tasks 5/5; 14k document 3/3 facts, 105k 20/20. Chat, thinking, tool call and image pass.
Reading: the first engine start after the image build read long prompts ~15% slower (4,300-4,600 tok/s, four prompts). After a restart both engines read the
same prompts equally fast: `v0.2.42b` 5,430 and 5,367, `v0.2.42n` 5,428 and 5,377. The cause is not known; restart the container after a build.
Rollback: `~/Projects/strata-avalanche/scripts/switch_engine.sh v0.2.42b`.

### Big swings (5% and up): what is in and out

| Idea | Best case | Status |
|---|---|---|
| DFlash2 drafter | +5% on one document | testing on seven kinds of text (`dr42`) |
| Drafter fine-tuned on this model's own output | Strata got +11.4% accepted drafts, +3-4.5% speed on a Mac, for another model | only if DFlash2 wins |
| Smaller dense weights (Q8/Q6 -> Q4) | ~300 MB of ~1.1 GB read a round, 0.5 ms of 13.2: under 4%, and may cost quality | dropped |

### Stage `dr42`: DFlash2 on seven kinds of text (server, greedy, two prompts a kind, 2026-12-26 01:16)

Change of tok/s against `v42n` (MTP layer, window 4). `dfNpC` = Q4_0 pack, window N, confidence 0.C; `dq` = Q8_0 pack.

| Setting | chat | code | edit | think | json | digest | story | mean |
|---|---|---|---|---|---|---|---|---|
| `v42n`, tok/s | 188.2 | 289.7 | 378.7 | 286.1 | 295.8 | 262.9 | 155.2 | |
| `df5p35` | -1% | +7% | +2% | +11% | +3% | -5% | +1% | +2.7% |
| `df6p35` | -1% | +9% | +6% | +16% | +5% | -4% | 0% | **+4.4%** |
| `df6p50` | -1% | +10% | +7% | +16% | +5% | -5% | -1% | **+4.4%** |
| `df8p35` | -2% | +7% | +6% | +19% | +5% | -5% | 0% | +4.1% |
| `df8p20` | -8% | +3% | +4% | +17% | +4% | -10% | -5% | +0.4% |
| `dq6p35` | -2% | +8% | +6% | +16% | +5% | -5% | 0% | +3.7% |
| `dq8p35` | -3% | +9% | +5% | +17% | +6% | -6% | 0% | +3.6% |

The Q8_0 pack is no better: keep Q4_0. One run each; repeats differ by about 1%.
A first try of this stage was void: with no `drafting` key the server replaces the draft arguments, so it ran the MTP layer with wider windows (kept in
`drafter_eval/mtp_wide/`: -1.4% at 5, -6% at 6, -16% at 8). `drafter_eval.py` now stops when the wrong drafter is loaded.

### Stage `wc42`: what a wider window costs, and a register spill

Kernel traces at widths 1, 4 and 8. `gr_down_q8_fast_kernel` (81 launches a round) takes 8.9 us at width 4 and 20.0 us at 8. The compiled kernel needs 256 VGPRs plus 204
spilled ones at width 8 (6: 96, 7: 152, 5: none), 508 bytes of scratch a thread. No other kernel that runs in decode spills registers. Change (`LEAN`): stage four
tokens at a time, load a row's weights just before use; same operations in the same order. Stage `gl42` checks it with a hash of every window.

### Stage `gl42`: the spill-free kernel gains nothing (rejected)

`LEAN` still spills (width 8: 204 -> 118 VGPRs, the compiler moves the loads back together). At width 8: old 20.78, lean 20.71, 2 rows a warp 21.11, 1 row a warp
(12 spilled) 20.62 ms/round. The spill was not what makes wide windows slow. The window hashes differ from the old kernel's from the 12th window on; not
investigated, because the change is out.

### Trace of a DFlash2 run (`td42`, window 6, confidence 0.5)

10.9 ms of kernel time a round, 1,066 launches (MTP: ~1,270). Experts 2.1 ms; everything else is below 0.6 ms a kernel. No single kernel is worth 5%.

### DFlash2 through the gates (01:25-02:00)

| Gate | `v42n` (MTP) | `v42df6p50` (DFlash2, window 6, confidence 0.5) |
|---|---|---|
| Seven kinds of text, repeat | reference | +4.4% and +4.5% (+5.3% against the reference's second run) |
| 20 coding sessions | 20/20, 16.4 s a task | 20/20, 15.6 s a task, same token and turn averages |
| MMLU-Pro | 638/1,200 | 638/1,200 |
| MATH | 135/150 | 135/150 |

All 1,350 exam texts are identical character for character: on this engine the drafter does not change the text.

### `v0.2.42d` live (01:58)

`ab.py`: 239.6/240.7 -> **259.0 tok/s**, same text hash (`8c2f16159032`). Chat, thinking, tool, image pass; 14k 3/3 facts, 105k 20/20.
Reading 62k prompts, alternating the engines after a restart each: `v42n` 5,017 5,008 5,429 5,067, `v42d` 4,840 4,819 4,853 4,824 tok/s: 4-11% slower. The coding
sessions include that cost and are still 5% faster.
Tried: allow the last-layer row prune with the drafter's taps on (`prefill.cpp`). 3,707 against 3,701 tok/s on 76k and the text changes. Rejected, reverted.

### Tuning the drafter on this model's own replies (`drafter_tune/`, started 02:00)

`prompts.py` 2,400 prompts from topic templates and open-source code and docs (no chat history, exam or `drafter_eval` prompts) -> `gen.py` replies by the live engine ->
`dump.py` records the drafter's inputs (`STRATA_R9700_TEACHER_DUMP`) -> `train.py` tunes everything but the two codebooks -> pack -> `drafter_eval.py`.
The PyTorch drafter agrees roughly with the engine (code 3.63 tokens a round on its own texts; the engine 3.97 on the test prompts).

Result (05:26): **rejected.** 1,491 replies (1.38M tokens), 1,489 recorded, about 65 minutes of training. On held-out texts the estimate improved 0.9% at best
(4.353 -> 4.315 ms a token). On the engine, mean speed on the seven kinds of text against the untuned drafter run in between:
confidence 0.35 +1.0%, 0.50 -6.1%, 0.65 -3.8%. The untuned drafter's own three runs span 1.6%, so +1.0% is noise.
Tokens a round: thinking rose (4.09 -> 4.27 at 0.35), code fell (3.97 -> 3.90). The published drafter is already near what this method reaches.
`v0.2.42d` wrote all the training replies in 100 minutes of constant load without an error in its log.

### The R9700 paths on this card (started 05:30)

Strata keeps a family of fast paths for the Radeon AI PRO R9700 (gfx1201, 64 CUs: this card's chip) behind a 30 GB memory check.
Test build `strata-42r97`: `STRATA_R9700_16G=BITS` opens them by family (1 verify, 2 drafter, 4 prompt, 8 kqp); unset = unchanged.

Speed on the seven kinds of text against the current engine run in the same round (`v42df6p50.d`):

| Setting | Opened | chat | code | edit | think | json | digest | story | mean |
|---|---|---|---|---|---|---|---|---|---|
| `v42df6p50.d` | nothing | 187 | 321 | 399 | 333 | 314 | 245 | 154 | reference |
| `dr1x` | verify, exact mode | 183 | 318 | 424 | 356 | 317 | 257 | 154 | +2.2% |
| `dr1` | verify, fast mode | 183 | 343 | 502 | 373 | 347 | 279 | 151 | +8.9% |
| `dr5` | verify + prompt | 186 | 348 | 498 | 398 | 354 | 263 | 153 | +9.9% |
| `dr7` | verify + prompt + drafter (trees up to 32) | 185 | 310 | 1,066 | 343 | 327 | 237 | 151 | +14.5% |
| `drnt16` | as `dr7`, no tree, window 16 | 191 | 344 | 772 | 384 | 346 | 266 | 153 | +16.4% |
| **`drs8`** | verify + prompt, window 8 | 201 | 384 | 548 | 447 | 383 | 275 | 157 | **+18.6%** |

`drs8` is the only one of these faster on every kind of text. Trees give very fast edits (long copies accepted at once) but slower code and thinking than `drs8`.
Drafter paths alone (2) do not run: they need the verify paths. kqp (8) adds nothing to 1+2.
Reading, fresh prompts, same test: 16-17k tokens 3,551-3,639 -> 6,585-7,017 tok/s; 76-79k 3,648-3,701 -> 7,280-7,384 tok/s: twice as fast.
Fast mode is not bit-exact with the stock path, so the text can differ: exams and coding sessions decide.

Gate for `drs8` (06:26): MMLU-Pro 637/1,200 (current engine 638), MATH 134/150 (135), speed repeat +19.3%, coding sessions 20/20.
**Not adopted all the same:** those 20 sessions used 253,065 tokens and 168 turns with 6 failed calls; the current engine needs 36,535 tokens, 128 turns, none.
No earlier engine used more than 42,740 on the 20 sessions. The exams have short prompts and miss this. (An image build ran at the same time; that explains seconds, not tokens.)
The verify family alone (`ds1`, window 8) uses normal token counts on the same tasks, so the prompt family (4) is what hurts.

**`ds1`** = verify family alone (`STRATA_R9700_16G=1`), windows of 8. Gate (06:30-06:48):

| Test | Current engine (`v42df6p50`) | `ds1` |
|---|---|---|
| Seven kinds of text | reference | **+16.4%** (chat 199, code 378, edit 524, think 433, json 390, digest 268, story 154 tok/s) |
| Coding sessions | 20/20, 15.6 s a task, 36,535 tokens, 0 failed calls | 20/20, **13.1 s** a task, 25,515 tokens, 0 failed calls |
| MMLU-Pro | 638/1,200 | 629/1,200 (28 lost, 19 won, p = 0.24) |
| MATH | 135/150 | 132/150 (4 lost, 1 won, p = 0.38) |
| Reading, 76-79k tokens | 3,648-3,701 tok/s | 3,667-3,702 tok/s |

Both exam scores are lower and each is within chance. For: 932 of the 1,200 MMLU answers are word for word the same, more than for the rounding changes adopted
earlier (805-873), and `drs8`, which contains the same paths, scored 637 and 134. A loss of up to about 2 points on MMLU cannot be excluded (95%: -1.9 to +0.4).
Decision: adopt, keep `v0.2.42d` (text identical to the MTP engine) for rollback.

Which part of the prompt family hurts (first 6 sessions; `ds1` 7,257 tokens, 36 turns): row selection off: 13,571 tokens, 49 turns; attention parts off: 15,418
tokens on one task alone; matrix parts off: 22,324 and 20,905 tokens on two tasks. No single part explains it; row selection is the largest.

### `v0.2.42r` live (06:58)

`ab.py` **284.2 tok/s** (259.0 before, 239.6 for MTP). Chat, thinking, tool, image pass; 14k 3/3 facts (3.4 s), 105k 20/20 (25.4 s); about 435 MiB of VRAM free.

Soak, 15 minutes (06:59-07:13): 159 jobs, no error, no missed fact, no failed tool call, least free VRAM 396 MiB. 10 jobs are marked "text changed": a greedy
reply was not the same as its first copy. Checked with `repeat_eval.py 8`: 3 of 4 prompts always the same text, one had two versions that part at
"most recently used" / "recently used" in a code comment. Likely cause (not proven): the fast matrix paths round differently at different window widths, and the width depends on timing.
`v0.2.42d` and earlier repeat exactly. Consequence: identical-text checks no longer work with the fast paths.

### Next lead: matrix parts of the prompt family only (`v42dpsa`, 07:14-07:20)

Row selection and attention parts off (`STRATA_R9700_16G=5` plus `STRATA_R9700_Q4_PF_{LSA,SELECT,SEL_F16,SEL_H16,TOPK_V2,PA_PIPE,PA_FAST,PA_Q8}=0`): reading 6,942-7,030 tok/s on 76-79k tokens
(live setup 3,667-3,702), coding sessions 20/20, 130 turns, 56,310 tokens, 2 failed edits. Better than the full family (253,065 tokens) but above `ds1` (25,515) and above every
earlier engine (at most 42,740). Not live. Open: exams, a repeat of the sessions, and which matrix part adds the tokens.

### Afternoon of 2026-12-26: stuck sessions and the fast reader

Repeat of the greedy coding sessions with the live setup (`ds1.b`): one session of 17 looped (77,573 tokens, nothing fixed). At temperature 0.6, two rounds of 20 each:

| Setting | Solved | Tokens | Longest | Failed calls | s a session |
|---|---|---|---|---|---|
| `v42df6p50` (`v0.2.42d`) | 40/40 | 128,405 | 7,848 | 3 | 23.8 |
| `v42ds1` (`v0.2.42r`) | 40/40 | 126,126 | 9,749 | 2 | 22.4 |
| `v42dpsa2` (`v0.2.42f`) | 40/40 | 140,112 | 10,010 | 2 | 21.3 |

`v0.2.42r` also looped in the first NES game run (over 500 equal steps at temperature 0.6, in a harness without protection).
`v42dpsa2` = `STRATA_R9700_16G=5` with the select, attention, DEQUANT and W16_CACHE parts off: MMLU-Pro 641/1,200, MATH 135/150, greedy sessions 20/20.
Live as `v0.2.42f` (12:11): 284.9 tok/s writing; 13,718 tokens read at 6,168 and 104,939 at 6,551 tok/s; facts 3/3 and 20/20 (17.3 s against 25.4 s);
soak 189 jobs, no error or wrong fact, 8 greedy repeats with other wording, least free VRAM 331 MiB. Main engine after the NES runs.

### Evening of 2026-12-26 (stopped by Tony at 21:22)

- NES game, one run each, none playable: 2-bit r (does not build), 2-bit d (freezes when no button is held after START), 2-bit in OpenCode (no ROM), 3-bit (scrambled screen),
  4-bit (viewer of grey cave pictures). Files: `benchmarks/nes-game-2026-12-26/`. The first round is in `first/`; the trimming of old messages cost r about 24 of 60 minutes.
- 256K context (`v0.2.42f256`): 207,255 tokens read at 6,214 tok/s, 40 of 40 facts, 277 tok/s writing, but only 27 MiB of VRAM free at the lowest point.
- Strata v0.2.44, ABBA, stage `up44`, rounds 2-4 (round 1 noisy, dropped), 80 of 80 outputs identical: lane swaps +1.0% (reading +0.7%), single-wave +0.7%, K-quant pair +0.5%,
  route gate +1.8%, all +4.4% (rounds 3 and 4).
- 3-bit and 4-bit on the `v0.2.42d` image crash: `Illegal opcode in command stream`, `HSA_STATUS_ERROR_INVALID_PACKET_FORMAT`. Load test `crash97.sh`: everything on crashed after
  220 and 478 s; without our three switches 603 s clean, then a crash after 87 s; without Q4_ARCH/FUSE_CONVAB/QDEDUP/ROUTE_GATE a crash after 541 s; without MMVF_ROWS/LFUSE/LFUSE_PAIR/
  GRID_PAD/ROUTE_GATE/ONEWAVE 731 s clean; MTP drafter 607 and 739 s clean; plain switches 605 s clean, repeat stopped by hand. So probably DFlash2 together with the LFUSE group, only
  with experts in RAM. Lane swaps were compiled into every variant. Same symptom upstream: #9904. 2-bit: no such fault in the kernel log since 2026-12-25.

## Summary of the night (2026-12-25 23:52 to 2026-12-26 07:25)

| Engine | Live at | Writing | Change |
|---|---|---|---|
| `v0.2.42b` | 22:01 | 224 tok/s | current Strata with our kernels |
| `v0.2.42n` | 00:22 | 240 tok/s | fewer GPU launches |
| `v0.2.42d` | 01:58 | 259 tok/s | DFlash2 drafter, same text |
| **`v0.2.42r`** | 06:58 | **284 tok/s** | R9700 verify paths, windows of 8 |

+27% in one night; 194 tok/s on the morning of 2026-12-25. Tried and dropped: drafter tuning (no gain), smaller dense weights, spill-free kernel, last-layer prune
with the drafter, full R9700 prompt family (rambling), drafter trees (fast edits, slower code).

## Questions for Tony

1. Does UD-IQ2_M feel as good as Q3 on your real work? The tests are near their ceiling, and by KL it is further from Q4
   than Q3 is (0.151 against 0.104). Your judgement on real tasks decides whether it stays.
2. Do you run GPU programs (games, video) while the model is loaded? If so, a larger reserve would be safer.
3. May I delete UD-IQ2_XS and UD-IQ2_S? They were downloaded for these tests and are not in use.
4. Do you want to file the upstream megakernel report (TODO task 7)? It is a public post, so I have not done it.
5. `v0.2.42r` is 10% faster live than `v0.2.42d`, but its exam scores are slightly lower (within chance). If answers feel worse: `scripts/switch_engine.sh v0.2.42d`. Which do you prefer?
6. Shall I test the matrix-only prompt paths further (`v42dpsa`)? Reading would be nearly twice as fast; it needs both exams and repeated coding sessions, about 40 minutes without chat.
   Does it matter to you that a repeated question can now get slightly different wording at temperature 0?
7. Do you want to offer Strata pull requests (register lane swaps, single-wave launch, K-quant pair, route gate, R9700 paths on 16 GB cards)? You must know every line, their rule.
8. May I delete the Q8_0 reference (`/mnt/storage/models/Q8_0`, 60 GB) and the drafter training data (`/mnt/storage/models/dflash2-tune`, about 40 GB)? I made or downloaded both.
9. `strata-avalanche` has no GitHub remote. Do you want one? Its recipe is copied to `docker/avalanche/` here.
