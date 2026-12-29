#!/usr/bin/env bash
set -u
OUT=/home/tonym/Projects/strata/benchmarks/long-context-2026-12-22/trace/V42F_PROFILE
rm -rf "$OUT"
mkdir -p "$OUT"
cleanup() {
  docker start strata-avalanche-strata-1 >/dev/null 2>&1 || true
  powerprofilesctl set power-saver || true
}
trap cleanup EXIT

powerprofilesctl set performance || true
docker stop strata-avalanche-strata-1 >/dev/null 2>&1
sleep 3

# Run 1024-token greedy decode under rocprofv3 using exact v42dpsa2 flags (v0.2.42f)
MODEL=/mnt/storage/models/UD-IQ2_M/Qwen4-35B-A3B-UD-IQ2_M-00001-of-00002.gguf
PACK=/home/tonym/Projects/strata/docker/strata-qwen4/data/packs/Qwen4-35B-A3B-UD-IQ2_M
PROF=/home/tonym/Projects/strata/docker/strata-qwen4/data/run/qwen4-35b-learned-profile.bin
HEAD=/home/tonym/Projects/strata/docker/strata-qwen4/data/heads/qwen4-35b-a3b-head-q4_0.gguf
DRAFTER=/home/tonym/Projects/strata/docker/strata-qwen4/data/draft/qwen4-35b-a3b-dflash2.q4_0.pack
DVOC=/home/tonym/Projects/strata/docker/strata-qwen4/data/draft/draft_vocab_qwen4.bin
BIN=/home/tonym/Projects/strata/build-42/bin/strata-42r97
[ -x "$BIN" ] || BIN=/home/tonym/Projects/strata/build-42/bin/strata-xxs1

STRATA_PLE_AUTO_RAM=1 STRATA_PF_FEWROWS=1 STRATA_QFUSE=1 STRATA_ROUTE_WIN=1 \
STRATA_MMVF_ROWS=1 STRATA_LFUSE=1 STRATA_LFUSE_PAIR=1 STRATA_MMVQ_ONEWAVE=2 STRATA_GRID_PAD=1 \
STRATA_Q8_PACKED=0 STRATA_Q6_PACKED=0 STRATA_Q45_PACKED=0 STRATA_GDN_SPLIT=0 STRATA_HIP_FAST_DEC=0 \
STRATA_Q4_ARCH=1 STRATA_ROUTE_GATE=1 STRATA_FUSE_CONVAB=1 STRATA_VERIFY_QDEDUP=1 \
STRATA_R9700_16G=5 STRATA_R9700_Q4_PF_LSA=0 STRATA_R9700_Q4_PF_SELECT=0 STRATA_R9700_Q4_PF_SEL_F16=0 \
STRATA_R9700_Q4_PF_SEL_H16=0 STRATA_R9700_Q4_PF_TOPK_V2=0 STRATA_R9700_Q4_PF_PA_PIPE=0 \
STRATA_R9700_Q4_PF_PA_FAST=0 STRATA_R9700_Q4_PF_PA_Q8=0 STRATA_R9700_Q4_PF_DEQUANT=0 \
STRATA_R9700_Q4_PF_W16_CACHE=0 \
rocprofv3 --kernel-trace -f csv -d "$OUT" -o v42f -- \
  "$BIN" --model "$MODEL" --pack "$PACK" --expert-profile "$PROF" --max-context 131072 \
  --prefill-chunk 16384 --kv int8 --expert-cache 10240 --spec 8 --draft dflash2 \
  --draft-model "$DRAFTER" --draft-tap block-input --draft-conf 0.50 --mtp-draft-vocab "$DVOC" \
  --greedy --tokens 512 --prompt "Write a Python class for an LRU cache with TTL, type hints, and pytest unit tests. Explain how it works." \
  > "$OUT/run.log" 2>&1
echo "rc=$?"
tail -n 20 "$OUT/run.log"
ls -lh "$OUT"
