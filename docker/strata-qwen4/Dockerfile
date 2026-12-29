# Strata + the jordan01236/strata-qwen4 patches (Qwen4-35B-A3B on RDNA4), built from source in a sandbox image.
#
# Everything fetched here is pinned: Strata and the fork by full git commit (git checks the content against the hash),
# ROCm by exact wheel version from AMD's TheRock index, Python packages by Strata's own pinned requirements.txt.
# The build needs the internet; the running container does not get it (see compose.yml).
#
#   docker compose build            (from this folder; ~10 GB of ROCm wheels, then a few minutes of compiling)

ARG UBUNTU=ubuntu:24.04

# ---------------------------------------------------------------- 1. build
FROM ${UBUNTU} AS build
ENV DEBIAN_FRONTEND=noninteractive PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential ca-certificates git python3 python3-venv python3-dev cmake ninja-build libnuma-dev patch \
    && rm -rf /var/lib/apt/lists/*

# ROCm from AMD's TheRock wheels for the gfx120X family (RX 9060/9070, R9700).
# 7.13: 7.10.0a20251120 (Strata 0.2.25's gfx120X pin) gave NaN output on prompts over ~100 tokens with Qwen4 on an RX 9070 XT.
ARG ROCM_INDEX=https://rocm.nightlies.amd.com/v2/gfx120X-all/
ARG ROCM_WHEEL=7.13.0a20260515
RUN python3 -m venv /opt/venv \
 && /opt/venv/bin/pip install --index-url "${ROCM_INDEX}" "rocm[libraries,devel]==${ROCM_WHEEL}" \
 && /opt/venv/bin/rocm-sdk path --root

ARG STRATA_COMMIT=781d7d55abe30e99eb9394a8601f68536cf99f6c
ARG FORK_COMMIT=a0afda2f052cb21565847d570bb2b9d96f3ef00d
RUN git clone --filter=blob:none --no-checkout https://github.com/Niko1221/Strata.git /src \
 && git -C /src checkout --quiet "${STRATA_COMMIT}" \
 && git clone --no-checkout https://github.com/jordan01236/strata-qwen4.git /fork \
 && git -C /fork checkout --quiet "${FORK_COMMIT}" \
 && git -C /src apply /fork/patches/0001-qwen4-engine.patch \
 && cd /src/terminal && patch -p1 < /fork/patches/0002-control-qwen4-effort.patch

# Strata Control's Python packages (Strata's pinned list) into the same venv
RUN /opt/venv/bin/pip install -r /src/terminal/requirements.txt

# The engine, with the fork's flags. Native CPU code: build this image on the machine that runs it.
ARG GPU_ARCH=gfx1201
# (the HIP_* / ROCM_PATH exports are what Strata's tools/packaging/build_hip_linux.sh sets for TheRock wheels)
RUN set -e; SP=/opt/venv/lib/python3.12/site-packages; R=$SP/_rocm_sdk_devel; \
    export HIP_PLATFORM=amd HIP_COMPILER=clang HIP_RUNTIME=rocclr ROCM_PATH=$R HIP_PATH=$R; \
    ls -d $R/lib/llvm/amdgcn/bitcode; \
    SYSDEPS=""; [ -d "$R/lib/rocm_sysdeps" ] && SYSDEPS=";$R/lib/rocm_sysdeps"; \
    cmake -S /src/engine -B /build -G Ninja -DCMAKE_BUILD_TYPE=Release -DSTRATA_BUILD_TESTS=OFF \
      -DSTRATA_ENABLE_HIP=ON -DSTRATA_ENABLE_CUDA=OFF -DSTRATA_GEOMETRY=q4_lite -DSTRATA_NATIVE_EXPERTS=ON \
      -DCMAKE_HIP_ARCHITECTURES=${GPU_ARCH} -DGPU_TARGETS=${GPU_ARCH} \
      -DCMAKE_HIP_COMPILER=$R/llvm/bin/clang++ -DCMAKE_HIP_COMPILER_ROCM_ROOT=$R \
      "-DCMAKE_PREFIX_PATH=$R;$SP/_rocm_sdk_libraries_gfx120X_all$SYSDEPS" \
      "-DCMAKE_HIP_FLAGS=--rocm-path=$R --rocm-device-lib-path=$R/lib/llvm/amdgcn/bitcode"; \
    cmake --build /build --target strata -j "$(nproc)"

# The picture reader (strata-vision: Strata's own Qwen vision tower, CPU only, no llama.cpp), for image input with the
# model's mmproj file (MMPROJ in .env). Native for this CPU, like the engine. It costs no VRAM.
RUN cmake -S /src/terminal/tools/vision -B /build-vision -G Ninja -DCMAKE_BUILD_TYPE=Release -DSTRATA_PORTABLE=OFF \
      -DSTRATA_VISION_METAL=OFF \
 && cmake --build /build-vision --target strata-vision -j "$(nproc)"

# Where the engine's ROCm libraries live (the same rule as Strata's setup.py), for the dynamic linker
RUN set -e; SP=/opt/venv/lib/python3.12/site-packages; \
    { echo "$(/opt/venv/bin/rocm-sdk path --root)/lib"; ls -d $SP/_rocm_sdk_libraries_gfx120X_all/lib; } > /rocm-libs.conf; \
    cat /rocm-libs.conf

# ---------------------------------------------------------------- 2. runtime
FROM ${UBUNTU}
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends python3 libnuma1 libgomp1 libatomic1 zlib1g tini ca-certificates \
    && rm -rf /var/lib/apt/lists/* /var/cache/apt/*

COPY --from=build /opt/venv /opt/venv
COPY --from=build /rocm-libs.conf /etc/ld.so.conf.d/rocm-wheels.conf
COPY --from=build /src/terminal /opt/strata/src/terminal
COPY --from=build /src/engine/third_party /opt/strata/src/engine/third_party
COPY --from=build /build/strata /opt/strata/engine/strata
COPY --from=build /build-vision/bin/strata-vision /opt/strata/engine/strata-vision
# hipBLASLt tuning tables beside the engine; the engine takes the one matching its hipBLASLt version, if any
COPY --from=build /src/terminal/tools/hip/ /opt/strata/engine/tuning/
COPY --from=build /fork/configs/qwen4-35b-neutral-profile.bin /opt/strata/qwen4-35b-neutral-profile.bin
COPY entrypoint.sh make_config.py /opt/strata/

# Fail the build if the engine cannot find a library
RUN ldconfig && chmod 0755 /opt/strata/entrypoint.sh \
 && if ldd /opt/strata/engine/strata | grep 'not found'; then echo "missing libraries"; exit 1; fi

# Unprivileged user; it owns only /data (the control folder stays root-owned and read-only)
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
