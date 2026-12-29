#!/usr/bin/env bash
# staged.sh: after the crash tests: the 2-bit engine v0.2.42f builds the game in six checked stages
C=/home/tonym/Projects/strata-avalanche; cd "$(dirname "$0")"
while pgrep -f '^bash ./crash97.sh' >/dev/null; do sleep 3; done; sleep 15
while pgrep -f '^bash ./crash97.sh' >/dev/null; do sleep 3; done
trap 'powerprofilesctl set power-saver' EXIT; powerprofilesctl set performance
grep -q "STRATA_R9700_16G=5" $C/.env || bash $C/scripts/switch_engine.sh v0.2.42f
until [ "$(docker inspect --format '{{.State.Health.Status}}' strata-avalanche-strata-1)" = healthy ]; do sleep 2; done
grep -E '^(MODEL_GGUF|MAX_CONTEXT)' $C/.env; python3 nes_staged.py v0.2.42f-staged 180
