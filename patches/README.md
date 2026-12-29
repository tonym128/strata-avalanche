# patches/

Engine patches from this workspace we may want again. Production uses `docker/avalanche/patches/v0.2.42/0001-gfx1201-kernels.patch`; the `small-launches` and
`lfuse` patches here are its predecessors for 781d7d55.

## `avalanche-mk-grid-probe.patch`

Diagnostic patch for `engine/src/kernels/cuda/megakernel_gdn.cu` (the `STRATA_MEGAKERNEL=1`
persistent GDN dense chain). Two small changes:

1. honours `STRATA_MK_GRID=<n>` as a persistent-grid override — the existing
   `MkGdnArgs.grid` diagnostic field (previously nothing set it);
2. prints one stderr line per template instantiation on first use:
   `strata mk probe: grid sizing dev 0 map 0 ncols N: CUs X, occupancy Y blk/CU, safe grid Z`.

It is a probe, not a product change: both hooks are inert unless the megakernel runs, and
with `STRATA_MK_GRID` unset behaviour is unchanged apart from the print.

### Apply (host fork)

The host fork's `src/` is the Strata tree root (its `.gitignore` ignores `src/`):

```sh
cd ~/Projects/avalanche/src && patch -p1 < /path/to/avalanche-mk-grid-probe.patch
cd ~/Projects/avalanche/build/gfx1201 && ninja strata
```

The same file is recorded in the deployment repo at
`~/Projects/strata-avalanche/patches/history/0009-megakernel-grid-probe.patch`.

### Why it exists

> Correction, 2026-12-24: 32 is very likely the WGP count of this 64-CU chip, not a miscount, and the grid sweep
> below was skewed by CPU-slowed runs. The stalls are real; their cause is open.

On this machine (RX 9070 XT, gfx1201, 64-CU Navi 48; ROCm/HIP 7.17) the megakernel's launch
path sizes its persistent grid from `cudaDevAttrMultiProcessorCount`, which reports **32**
CUs — confirmed by an independent HIP program (`benchmarks/long-context-2026-12-22/cu_probe.cu`,
output in `raw/FU_cu_probe.txt`). `compute_safe_persistent_grid(32, 3 blocks/CU, reserve 2 CU)`
→ a 90-block grid, which trips the kernel's 1.5 s spin guard ("phase 2 stalled on CUDA0 ...
disabling megakernel and replaying") or runs silently 5–8× slow per round (rings 80–110 ms
vs 14 ms). Forcing the grid down helped monotonically (48→70 t/s, 32→89.5–127 t/s, rings
13.5–14.2 ms, clean on 2/2 reps; 16 still flaky with one 49.5 t/s draw). Even the best
clean grid-32 runs (123.5, 127.1 t/s) did not beat the shipped QFUSE config (127.7 median;
134.0 single draw), and QFUSE+mk was not additive (121.7). Verdict: megakernel stays off in
production; report the sizing bug upstream.
