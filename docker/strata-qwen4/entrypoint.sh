#!/bin/sh
# 1. prepare the Strata pack, MTP draft layer and tokenizer from the GGUF once (CPU only, written to /data);
# 2. write the run config; 3. start Strata Control's OpenAI-compatible server.
set -eu

: "${MODEL_GGUF:?set MODEL_GGUF to the first shard, relative to the models folder}"
: "${API_KEY:?set API_KEY (16+ characters: openssl rand -hex 24)}"
[ "${#API_KEY}" -ge 16 ] || { echo "API_KEY must be 16 characters or more" >&2; exit 2; }

GGUF="/models/$MODEL_GGUF"
[ -f "$GGUF" ] || { echo "model not found: $GGUF" >&2; exit 2; }
NAME=$(basename "$GGUF" .gguf | sed 's/-0000[0-9]-of-0000[0-9]$//')
TOOLS=/opt/strata/src/terminal/tools
export PACK=/data/packs/$NAME MTP=/data/mtp/$NAME GGUF NAME
mkdir -p /data/packs /data/mtp /data/run /data/home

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
  # MTP_EXTRA=--experts-q8 for UD-Q8_K_XL (its MTP experts are BF16)
  # shellcheck disable=SC2086
  python3 "$TOOLS/mtp_rt_qwen4.py" --gguf "$GGUF" --out "$MTP" ${MTP_EXTRA:-}
  touch "$MTP/.ready"
fi
PROFILE=/data/run/qwen4-35b-learned-profile.bin
[ -f "$PROFILE" ] || cp /opt/strata/qwen4-35b-neutral-profile.bin "$PROFILE"

python3 /opt/strata/make_config.py > /data/run/config.json
echo "[run] config: /data/run/config.json   engine log: /data/run/engine.log"

# On demand: LAZY=1 loads the model with the first request, not at start; IDLE_UNLOAD_S>0 unloads it (VRAM and RAM)
# after that many seconds without requests, and the next request loads it again.
set --
if [ "${LAZY:-0}" = 1 ]; then set -- "$@" --lazy; fi
if [ "${IDLE_UNLOAD_S:-0}" != 0 ]; then set -- "$@" --idle-unload "$IDLE_UNLOAD_S"; fi

cd /opt/strata/src/terminal
# 0.0.0.0 is inside the container only: compose publishes it on the host's 127.0.0.1 through the proxy
exec python3 -m serve.server --engine strata --config /data/run/config.json \
     --host 0.0.0.0 --port 8090 --parallel 1 --shutdown-timeout 30 "$@"
