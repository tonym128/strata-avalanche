#!/usr/bin/env bash
# Reproducible incremental gfx1201 (RX 9070 XT) build script for Avalanche.
# Uses host /opt/rocm by default (HIP 7.17 / rocprofv3). Override ROCM_PATH to use TheRock wheels.
#
# Usage:
#   scripts/build_gfx1201.sh [--configure-only] [--tests] [target...]
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="${AVALANCHE_SRC:-$ROOT/src/engine}"
BUILD="${AVALANCHE_BUILD:-$ROOT/build/gfx1201}"
GPU_ARCH="${GPU_ARCH:-gfx1201}"
ROCM_PATH="${ROCM_PATH:-/opt/rocm}"
BUILD_TYPE="${BUILD_TYPE:-Release}"
BUILD_TESTS=OFF
CONFIGURE_ONLY=0
TARGETS=()

for arg in "$@"; do
  case "$arg" in
    --configure-only) CONFIGURE_ONLY=1 ;;
    --tests) BUILD_TESTS=ON ;;
    -h|--help)
      sed -n '2,8p' "$0"
      exit 0
      ;;
    *) TARGETS+=("$arg") ;;
  esac
done

export HIP_PLATFORM=amd
export HIP_COMPILER=clang
export HIP_RUNTIME=rocclr
export ROCM_PATH
export HIP_PATH="$ROCM_PATH"

BITCODE="$ROCM_PATH/lib/llvm/amdgcn/bitcode"
if [[ ! -d "$BITCODE" && -d "$ROCM_PATH/amdgcn/bitcode" ]]; then
  BITCODE="$ROCM_PATH/amdgcn/bitcode"
fi
if [[ ! -d "$BITCODE" ]]; then
  echo "error: could not find amdgcn bitcode under $ROCM_PATH" >&2
  exit 1
fi

HIP_COMPILER_BIN="$ROCM_PATH/lib/llvm/bin/clang++"
if [[ ! -x "$HIP_COMPILER_BIN" ]]; then
  HIP_COMPILER_BIN="$ROCM_PATH/llvm/bin/clang++"
fi

CMAKE_ARGS=(
  -S "$SRC"
  -B "$BUILD"
  -G Ninja
  -DCMAKE_BUILD_TYPE="$BUILD_TYPE"
  -DSTRATA_BUILD_TESTS="$BUILD_TESTS"
  -DSTRATA_ENABLE_HIP=ON
  -DSTRATA_ENABLE_CUDA=OFF
  -DSTRATA_GEOMETRY=q4_lite
  -DSTRATA_NATIVE_EXPERTS=ON
  -DCMAKE_HIP_ARCHITECTURES="$GPU_ARCH"
  -DGPU_TARGETS="$GPU_ARCH"
  -DCMAKE_HIP_COMPILER="$HIP_COMPILER_BIN"
  -DCMAKE_HIP_COMPILER_ROCM_ROOT="$ROCM_PATH"
  -DCMAKE_PREFIX_PATH="$ROCM_PATH"
  -DCMAKE_HIP_FLAGS="--rocm-path=$ROCM_PATH --rocm-device-lib-path=$BITCODE"
)

if command -v ccache >/dev/null 2>&1; then
  CMAKE_ARGS+=(
    -DCMAKE_C_COMPILER_LAUNCHER=ccache
    -DCMAKE_CXX_COMPILER_LAUNCHER=ccache
    -DCMAKE_HIP_COMPILER_LAUNCHER=ccache
  )
fi

echo "[avalanche] configuring $BUILD (arch=$GPU_ARCH, rocm=$ROCM_PATH, tests=$BUILD_TESTS)"
cmake "${CMAKE_ARGS[@]}"

if [[ "$CONFIGURE_ONLY" -eq 1 ]]; then
  echo "[avalanche] configure-only done."
  exit 0
fi

if [[ "${#TARGETS[@]}" -eq 0 ]]; then
  TARGETS=(strata)
fi

JOBS="${JOBS:-$(nproc)}"
echo "[avalanche] building target(s): ${TARGETS[*]} (-j $JOBS)"
cmake --build "$BUILD" --target "${TARGETS[@]}" -j "$JOBS"
echo "[avalanche] done: $BUILD"
