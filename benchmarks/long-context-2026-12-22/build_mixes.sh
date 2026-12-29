#!/bin/sh
# Build the one-block mixes and unpack-ready folders for the `scan` stage (about 14 GB each, on the NVMe drive).
set -eu
cd "$(dirname "$0")"
M=/mnt/storage/models; D=$HOME/Projects/strata/docker/strata-qwen4/data; P=Qwen4-35B-A3B
S=$M/UD-IQ2_S/$P-UD-IQ2_S-00001-of-00002.gguf; Q=$M/UD-Q3_K_XL/$P-UD-Q3_K_XL-00001-of-00002.gguf
place() { ln -sfn "$M/UD-Q3_K_XL/$P-UD-Q3_K_XL-00002-of-00002.gguf" "$D/mix/$1/$P-$1-00002-of-00002.gguf"; }
mkdir -p "$D/mix/UD-IQ2_M"; place UD-IQ2_M
[ -f "$D/dl/UD-IQ2_M-1.part" ] && mv "$D/dl/UD-IQ2_M-1.part" "$D/mix/UD-IQ2_M/$P-UD-IQ2_M-00001-of-00002.gguf"
./prep_model.sh UD-IQ2_M | tail -1
for a in 0 8 16 24 32; do
  n=MIX-S-Q3L$a; mkdir -p "$D/mix/$n"; place "$n"; f=$D/mix/$n/$P-$n-00001-of-00002.gguf
  [ -f "$f" ] || python3 splice_gguf.py "$S" "$f" "$Q=$a-$((a + 7))"
  ./prep_model.sh "$n" | tail -1
done
