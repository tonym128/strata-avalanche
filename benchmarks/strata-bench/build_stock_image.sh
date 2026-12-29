#!/usr/bin/env bash
# Builds stock Strata v0.2.42 as a Docker image: our image with its engine binary replaced by one compiled from the same
# pinned Strata commit without our gfx1201 kernel patch (the patch only touches engine sources, so nothing else differs).
# Reusing the image's own ROCm keeps this small (~200 MB of new layers): a full build would need ~30 GB of free disk.
# Usage: build_stock_image.sh [TAG] [BASE]   (default strata-avalanche:stock, from strata-avalanche:v0.2.42f)
set -euo pipefail
TAG="${1:-strata-avalanche:stock}"
BASE="${2:-strata-avalanche:v0.2.42f}"
SRC="${STRATA_COMPOSE_DIR:-$HOME/Projects/strata-avalanche}"
COMMIT="$(sed -n 's/^ARG STRATA_COMMIT=//p' "$SRC/Dockerfile")"
[ -n "$COMMIT" ] || { echo "no STRATA_COMMIT in $SRC/Dockerfile"; exit 1; }
if grep -h '^+++ b/' "$SRC"/patches/v0.2.42/*.patch | grep -qv '^+++ b/engine/'; then
  echo "our patch now changes more than the engine; this script would not give a stock image"; exit 1
fi
docker image inspect "$BASE" >/dev/null || { echo "no base image $BASE"; exit 1; }
docker build -t "$TAG" --build-arg BASE="$BASE" --build-arg STRATA_COMMIT="$COMMIT" - <<'DOCKERFILE'
ARG BASE
FROM ${BASE} AS build
USER root
RUN apt-get update && apt-get install -y --no-install-recommends build-essential ca-certificates git cmake ninja-build libnuma-dev
ARG STRATA_COMMIT
RUN git clone --filter=blob:none --no-checkout https://github.com/Niko1221/Strata.git /src \
 && git -C /src checkout --quiet "${STRATA_COMMIT}" && test -z "$(git -C /src status --porcelain)"
# the same configure line as the live Dockerfile
RUN set -e; SP=/opt/venv/lib/python3.12/site-packages; R=$SP/_rocm_sdk_devel; \
    export HIP_PLATFORM=amd HIP_COMPILER=clang HIP_RUNTIME=rocclr ROCM_PATH=$R HIP_PATH=$R; \
    SYSDEPS=""; [ -d "$R/lib/rocm_sysdeps" ] && SYSDEPS=";$R/lib/rocm_sysdeps"; \
    cmake -S /src/engine -B /build -G Ninja -DCMAKE_BUILD_TYPE=Release -DSTRATA_BUILD_TESTS=ON \
      -DSTRATA_ENABLE_HIP=ON -DSTRATA_ENABLE_CUDA=OFF -DSTRATA_GEOMETRY=q4_lite -DSTRATA_NATIVE_EXPERTS=ON \
      -DCMAKE_HIP_ARCHITECTURES=gfx1201 -DGPU_TARGETS=gfx1201 \
      -DCMAKE_HIP_COMPILER=$R/llvm/bin/clang++ -DCMAKE_HIP_COMPILER_ROCM_ROOT=$R \
      "-DCMAKE_PREFIX_PATH=$R;$SP/_rocm_sdk_libraries_gfx120X_all$SYSDEPS" \
      "-DCMAKE_HIP_FLAGS=--rocm-path=$R --rocm-device-lib-path=$R/lib/llvm/amdgcn/bitcode"; \
    cmake --build /build --target strata -j "$(nproc)"
FROM ${BASE}
COPY --from=build /build/strata /opt/strata/engine/strata
RUN ! ldd /opt/strata/engine/strata | grep 'not found'
DOCKERFILE
echo "built $TAG"
