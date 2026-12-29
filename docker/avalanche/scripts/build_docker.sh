#!/usr/bin/env bash
# Build the strata-avalanche Docker image (contains strata, q8_gemv_bench, strata-vision).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
IMAGE="${IMAGE:-strata-avalanche:local}"
GPU_ARCH="${GPU_ARCH:-gfx1201}"
ROCM_WHEEL="${ROCM_WHEEL:-7.13.0a20260515}"
exec docker build -t "$IMAGE" \
  --build-arg "GPU_ARCH=$GPU_ARCH" \
  --build-arg "ROCM_WHEEL=$ROCM_WHEEL" \
  "$ROOT"
