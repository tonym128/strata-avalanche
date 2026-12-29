# What we could offer to Strata (checked 2026-12-26, their newest release is v0.2.44)

Their rules (`.github/CONTRIBUTING.md`): Tony must understand every line and run the checks; one problem per PR; ABBA runs with decode and prefill numbers and commit SHAs;
Golden-36 KLD against BF16 for anything that changes numbers; scope agreement in an issue before changing defaults; evidence goes to an existing thread if there is one.
Our patch still applies to v0.2.44; `native_mmvq.cu`, `verify.cpp` and `native_moe.cu` are unchanged since v0.2.42. The 30 GiB check is still there.

| # | Finding | Where | State | Missing |
|---|---|---|---|---|
| 1 | R9700 fast prompt paths damage answers when VRAM is nearly full: exams pass, coding sessions use 7 times the tokens. Clean with `PF_PA_Q8=0`, `PF_PA_FAST=0`, `PF_PA_PIPE=0` and the select paths off | Comment on #10026 (open). Its author found nearly the same switches: `PF_W16_BF16=0`, `PF_PA_Q8=0`, `STRATA_SELECT_WMMA=0` | Observed on v0.2.42 with the memory check opened. That it is the same fault is likely, not shown | Smallest switch set, on v0.2.44 |
| 2 | The R9700 paths work on a 16 GB RX 9070 XT (opt-in): reading 3,700 -> 7,000 tok/s, writing +16% | New `[Engine]` issue for scope, then a small PR | Coding sessions of the writing part under test (one session got stuck) | That test, Golden-36, ABBA on v0.2.44 |
| 3 | Kernel changes with identical text: register lane swaps (+2.3%), single-wave launch (+3.6%), K-quant pair, route gate | One PR each | Live since 2026-12-25 | ABBA on v0.2.44, their cleanroom checks |
| 4 | Megakernel grid is sized for 32 CUs on a 64 CU card | Issue | Measured 2026-12-24 | Check on v0.2.44 |

Not worth offering: drafter tuning (no gain), spill-free kernel, prune with taps. Related reports: #11427 (9070 XT on Windows, about 2,000 tok/s reading), #10080, #7242 (crashes and stalls in fast mode, v0.2.37-0.2.40).
