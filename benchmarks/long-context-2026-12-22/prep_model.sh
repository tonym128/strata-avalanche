#!/bin/sh
# Build the pack, tokenizer and MTP layer for a downloaded quant, as docker/strata-qwen4/entrypoint.sh does.
# Usage: prep_model.sh UD-IQ2_S
set -eu
D=$HOME/Projects/strata/docker/strata-qwen4/data
M=/mnt/storage/models; [ -d "$D/mix/$1" ] && M=$D/mix  # locally built mixes
N=Qwen4-35B-A3B-$1; G=$M/$1/$N-00001-of-00002.gguf; T=$HOME/Projects/avalanche/src/terminal/tools
[ -f "$G" ] || { echo "missing $G" >&2; exit 2; }
if [ ! -f "$D/packs/$N/.ready" ]; then
  python3 "$T/iq_pack.py" --gguf "$G" --out "$D/packs/$N" --compat-bf16
  python3 "$T/strata_tokenizer.py" --gguf "$G" --out "$D/packs/$N/tokenizer" --check
  touch "$D/packs/$N/.ready"
fi
if [ ! -f "$D/mtp/$N/.ready" ]; then
  python3 "$T/mtp_rt_qwen4.py" --gguf "$G" --out "$D/mtp/$N"
  touch "$D/mtp/$N/.ready"
fi
echo "$1 ready"
