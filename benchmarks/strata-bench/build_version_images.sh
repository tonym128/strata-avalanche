#!/usr/bin/env bash
# Builds two images of another Strata release: stock, and with the live gfx1201 kernel patch on top.
#   build_version_images.sh v0.2.44   ->  strata-avalanche:stock-v0.2.44 and strata-avalanche:ours-v0.2.44
# Engine and server code come from that release; ROCm, entrypoint and settings code come from our live image, so only
# Strata itself differs. The patched engine is an incremental rebuild of the stock one.
set -euo pipefail
VER="${1:?release tag, e.g. v0.2.44}"
BASE="${2:-strata-avalanche:v0.2.42g}"
SRC="${STRATA_COMPOSE_DIR:-$HOME/Projects/strata-avalanche}"
docker image inspect "$BASE" >/dev/null || { echo "no base image $BASE"; exit 1; }
WORK="$(mktemp -d)"
trap 'rm -r -- "$WORK"' EXIT
cp "$SRC"/patches/v0.2.42/*.patch "$WORK/"
cp "$SRC/scripts/mtp_rt_qwen4.py" "$WORK/"
cat > "$WORK/Dockerfile" <<'DOCKERFILE'
ARG BASE
FROM ${BASE} AS build-stock
USER root
RUN apt-get update && apt-get install -y --no-install-recommends build-essential ca-certificates git cmake ninja-build libnuma-dev
ARG VER
RUN git clone --filter=blob:none --no-checkout https://github.com/Niko1221/Strata.git /src \
 && git -C /src checkout --quiet "${VER}" && git -C /src rev-parse HEAD > /strata-commit && cat /strata-commit
RUN /opt/venv/bin/pip install --no-cache-dir --dry-run -r /src/terminal/requirements.txt | tee /tmp/pip.txt && ! grep -q 'Would install' /tmp/pip.txt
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

FROM ${BASE} AS stock
USER root
RUN rm -r /opt/strata/src/terminal /opt/strata/src/engine/third_party
COPY --from=build-stock /src/terminal /opt/strata/src/terminal
COPY --from=build-stock /src/engine/third_party /opt/strata/src/engine/third_party
COPY --from=build-stock /build/strata /opt/strata/engine/strata
COPY --from=build-stock /strata-commit /opt/strata/strata-commit
COPY mtp_rt_qwen4.py /opt/strata/src/terminal/tools/mtp_rt_qwen4.py
RUN ! ldd /opt/strata/engine/strata | grep 'not found'
USER strata

FROM build-stock AS build-ours
COPY *.patch /patches/
RUN set -e; for p in /patches/*.patch; do git -C /src apply "$p"; done; \
    R=/opt/venv/lib/python3.12/site-packages/_rocm_sdk_devel; \
    export HIP_PLATFORM=amd HIP_COMPILER=clang HIP_RUNTIME=rocclr ROCM_PATH=$R HIP_PATH=$R; \
    cmake --build /build --target strata -j "$(nproc)"

FROM stock AS ours
COPY --from=build-ours /build/strata /opt/strata/engine/strata
RUN ! ldd /opt/strata/engine/strata | grep 'not found'
DOCKERFILE
for t in stock ours; do
  docker build --target "$t" -t "strata-avalanche:$t-$VER" --build-arg BASE="$BASE" --build-arg VER="$VER" "$WORK"
done
docker run --rm --entrypoint sh "strata-avalanche:ours-$VER" -c 'cat /opt/strata/strata-commit; sha256sum /opt/strata/engine/strata'
docker run --rm --entrypoint sh "strata-avalanche:stock-$VER" -c 'cat /opt/strata/strata-commit; sha256sum /opt/strata/engine/strata'
