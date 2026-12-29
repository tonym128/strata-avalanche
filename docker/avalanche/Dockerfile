# Strata-Avalanche: Qwen4-35B-A3B tuned for AMD Radeon RX 9070 XT (gfx1201, RDNA 4, 16 GB GDDR6)
#
# Built from pinned Niko1221/Strata + jordan01236/strata-qwen4 patches + Avalanche gfx1201 patches.
# Includes:
#   - /opt/strata/engine/strata          (inference engine, DFlash 2 + Q6_K/Q4_0 head + gfx1201 q8_0_rows1 fix)
#   - /opt/strata/engine/q8_gemv_bench   (Q8_0 dense GEMV microbenchmark with --qwen4 shapes)
#   - /opt/strata/engine/strata-vision   (CPU-only Qwen vision tower)
#   - /opt/strata/make_quant_head_gguf.py (Q6_K -> Q4_0 / Q3_K LM head extractor/quantizer)
#
# Usage:
#   docker compose build
#   # or: ./scripts/build_docker.sh

ARG UBUNTU=ubuntu:24.04

# ---------------------------------------------------------------- 1. build
FROM ${UBUNTU} AS build
ENV DEBIAN_FRONTEND=noninteractive PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential ca-certificates git python3 python3-venv python3-dev cmake ninja-build libnuma-dev patch \
    && rm -rf /var/lib/apt/lists/*

# ROCm from AMD's TheRock wheels for the gfx120X family (RX 9060/9070, R9700).
# 7.13+: 7.10.0a20251120 (Strata 0.2.25's gfx120X pin) gave NaN output on prompts > ~100 tokens on RX 9070 XT.
ARG ROCM_INDEX=https://rocm.nightlies.amd.com/v2/gfx120X-all/
ARG ROCM_WHEEL=7.13.0a20260515
RUN python3 -m venv /opt/venv \
 && /opt/venv/bin/pip install --index-url "${ROCM_INDEX}" "rocm[libraries,devel]==${ROCM_WHEEL}" \
 && /opt/venv/bin/rocm-sdk path --root

# Strata v0.2.42 supports Qwen4-35B-A3B itself; only the RX 9070 XT kernels are ours
ARG STRATA_COMMIT=64056e7d70b1a39ab2a69bb5bb33896e881a7bfd
COPY patches/v0.2.42/ /patches/
RUN git clone --filter=blob:none --no-checkout https://github.com/Niko1221/Strata.git /src \
 && git -C /src checkout --quiet "${STRATA_COMMIT}" \
 && for p in /patches/*.patch; do git -C /src apply "$p" || exit 1; done

# Strata Control Python packages + numpy for automatic Q4_0 LM head generation
RUN /opt/venv/bin/pip install -r /src/terminal/requirements.txt numpy

# Build strata + q8_gemv_bench for gfx1201 (native CPU code for the build host)
ARG GPU_ARCH=gfx1201
RUN set -e; SP=/opt/venv/lib/python3.12/site-packages; R=$SP/_rocm_sdk_devel; \
    export HIP_PLATFORM=amd HIP_COMPILER=clang HIP_RUNTIME=rocclr ROCM_PATH=$R HIP_PATH=$R; \
    ls -d $R/lib/llvm/amdgcn/bitcode; \
    SYSDEPS=""; [ -d "$R/lib/rocm_sysdeps" ] && SYSDEPS=";$R/lib/rocm_sysdeps"; \
    cmake -S /src/engine -B /build -G Ninja -DCMAKE_BUILD_TYPE=Release -DSTRATA_BUILD_TESTS=ON \
      -DSTRATA_ENABLE_HIP=ON -DSTRATA_ENABLE_CUDA=OFF -DSTRATA_GEOMETRY=q4_lite -DSTRATA_NATIVE_EXPERTS=ON \
      -DCMAKE_HIP_ARCHITECTURES=${GPU_ARCH} -DGPU_TARGETS=${GPU_ARCH} \
      -DCMAKE_HIP_COMPILER=$R/llvm/bin/clang++ -DCMAKE_HIP_COMPILER_ROCM_ROOT=$R \
      "-DCMAKE_PREFIX_PATH=$R;$SP/_rocm_sdk_libraries_gfx120X_all$SYSDEPS" \
      "-DCMAKE_HIP_FLAGS=--rocm-path=$R --rocm-device-lib-path=$R/lib/llvm/amdgcn/bitcode"; \
    cmake --build /build --target strata q8_gemv_bench -j "$(nproc)"

# Build CPU-only vision tower (strata-vision)
RUN cmake -S /src/terminal/tools/vision -B /build-vision -G Ninja -DCMAKE_BUILD_TYPE=Release -DSTRATA_PORTABLE=OFF \
      -DSTRATA_VISION_METAL=OFF \
 && cmake --build /build-vision --target strata-vision -j "$(nproc)"

# Register ROCm wheel library paths for runtime linker
RUN set -e; SP=/opt/venv/lib/python3.12/site-packages; \
    { echo "$(/opt/venv/bin/rocm-sdk path --root)/lib"; ls -d $SP/_rocm_sdk_libraries_gfx120X_all/lib; } > /rocm-libs.conf; \
    cat /rocm-libs.conf

# ---------------------------------------------------------------- 2. runtime
FROM ${UBUNTU}
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
        python3 libnuma1 libgomp1 libatomic1 zlib1g tini ca-certificates \
    && rm -rf /var/lib/apt/lists/* /var/cache/apt/*

COPY --from=build /opt/venv /opt/venv
COPY --from=build /rocm-libs.conf /etc/ld.so.conf.d/rocm-wheels.conf
COPY --from=build /src/terminal /opt/strata/src/terminal
COPY --from=build /src/engine/third_party /opt/strata/src/engine/third_party
COPY --from=build /build/strata /opt/strata/engine/strata
COPY --from=build /build/q8_gemv_bench /opt/strata/engine/q8_gemv_bench
COPY --from=build /build-vision/bin/strata-vision /opt/strata/engine/strata-vision
COPY --from=build /src/terminal/tools/hip/ /opt/strata/engine/tuning/
COPY patches/qwen4-35b-neutral-profile.bin /opt/strata/qwen4-35b-neutral-profile.bin
COPY scripts/make_quant_head_gguf.py /opt/strata/make_quant_head_gguf.py
COPY scripts/mtp_rt_qwen4.py /opt/strata/src/terminal/tools/mtp_rt_qwen4.py
COPY entrypoint.sh make_config.py /opt/strata/

# Fail the build if any engine executable has unresolved shared libraries
RUN ldconfig && chmod 0755 /opt/strata/entrypoint.sh /opt/strata/make_quant_head_gguf.py \
 && if ldd /opt/strata/engine/strata | grep 'not found'; then echo "missing libraries for strata"; exit 1; fi \
 && if ldd /opt/strata/engine/q8_gemv_bench | grep 'not found'; then echo "missing libraries for q8_gemv_bench"; exit 1; fi

ARG APP_UID=1000
RUN (userdel -r ubuntu 2>/dev/null || true) && useradd --uid ${APP_UID} --user-group --home-dir /data/home --no-create-home strata \
 && mkdir -p /data && chown strata:strata /data
USER strata
ENV HOME=/data/home XDG_CACHE_HOME=/data/home/.cache XDG_STATE_HOME=/data/state XDG_CONFIG_HOME=/data/config \
    PATH=/opt/venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 LANG=C.UTF-8 \
    MALLOC_MMAP_THRESHOLD_=1048576 MALLOC_ARENA_MAX=4 STRATA_ENGINE_NICE=0 \
    GPU_PINNED_MIN_XFER_SIZE=1048576 HSA_USERPTR_FOR_PAGED_MEM=0
VOLUME ["/data"]
EXPOSE 8090
STOPSIGNAL SIGTERM
ENTRYPOINT ["/usr/bin/tini", "--", "/opt/strata/entrypoint.sh"]
