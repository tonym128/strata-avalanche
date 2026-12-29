#!/bin/sh
# 1. Prepare the Strata pack, MTP draft layer, tokenizer, and (optionally) Q4_0 LM head once into /data;
# 2. Write /data/run/config.json;
# 3. Start Strata Control's OpenAI-compatible server.
set -eu

: "${MODEL_GGUF:?set MODEL_GGUF to the first shard, relative to the models folder}"
: "${API_KEY:?set API_KEY (16+ characters: openssl rand -hex 24)}"
[ "${#API_KEY}" -ge 16 ] || { echo "API_KEY must be 16 characters or more" >&2; exit 2; }

GGUF="/models/$MODEL_GGUF"
[ -f "$GGUF" ] || { echo "model not found: $GGUF" >&2; exit 2; }
NAME=$(basename "$GGUF" .gguf | sed 's/-0000[0-9]-of-0000[0-9]$//')
TOOLS=/opt/strata/src/terminal/tools
export PACK=/data/packs/$NAME MTP=/data/mtp/$NAME GGUF NAME
mkdir -p /data/packs /data/mtp /data/heads /data/run /data/home

if [ ! -f "$PACK/.ready" ]; then
  echo "[prep] packing $NAME (once; several minutes)"
  rm -rf "$PACK"
  python3 "$TOOLS/iq_pack.py" --gguf "$GGUF" --out "$PACK" --compat-bf16
  python3 "$TOOLS/strata_tokenizer.py" --gguf "$GGUF" --out "$PACK/tokenizer" --check
  touch "$PACK/.ready"
fi
if [ ! -f "$MTP/.ready" ]; then
  echo "[prep] building the MTP draft layer"
  rm -rf "$MTP"
  # shellcheck disable=SC2086
  python3 "$TOOLS/mtp_rt_qwen4.py" --gguf "$GGUF" --out "$MTP" ${MTP_EXTRA:-}
  touch "$MTP/.ready"
fi

# Avalanche: auto-generate the Q4_0 LM head (286 MB, -31.4% vs Q6_K, +6.7% to +12.9% decode) if requested
if [ -n "${HEAD_GGUF:-}" ]; then
  export RESOLVED_HEAD_GGUF="/models/$HEAD_GGUF"
elif [ "${AUTO_Q40_HEAD:-1}" = "1" ]; then
  AUTO_HEAD="/data/heads/qwen4-35b-a3b-head-q4_0.gguf"
  if [ ! -f "$AUTO_HEAD" ]; then
    echo "[prep] generating Q4_0 LM head -> $AUTO_HEAD"
    python3 /opt/strata/make_quant_head_gguf.py "$GGUF" "$AUTO_HEAD" --format q4_0
  fi
  export RESOLVED_HEAD_GGUF="$AUTO_HEAD"
else
  export RESOLVED_HEAD_GGUF=""
fi

PROFILE=/data/run/qwen4-35b-learned-profile.bin
[ -f "$PROFILE" ] || cp /opt/strata/qwen4-35b-neutral-profile.bin "$PROFILE"

python3 /opt/strata/make_config.py > /data/run/config.json
echo "[run] config: /data/run/config.json   engine log: /data/run/engine.log"

set --
if [ "${LAZY:-0}" = 1 ]; then set -- "$@" --lazy; fi
if [ "${IDLE_UNLOAD_S:-0}" != 0 ]; then set -- "$@" --idle-unload "$IDLE_UNLOAD_S"; fi

cd /opt/strata/src/terminal
exec python3 -m serve.server --engine strata --config /data/run/config.json \
     --host 0.0.0.0 --port 8090 --parallel 1 --shutdown-timeout 30 "$@"
