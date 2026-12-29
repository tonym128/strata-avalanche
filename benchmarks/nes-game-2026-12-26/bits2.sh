#!/usr/bin/env bash
# bits2.sh (plain settings, after the crashes): 3-bit, then 4-bit build the game with 400,000 written tokens each (the 2-bit runs wrote 367k and 416k). Leaves v0.2.42f live.
C=/home/tonym/Projects/strata-avalanche; cd "$(dirname "$0")"
trap 'bash $C/scripts/switch_engine.sh v0.2.42f; powerprofilesctl set power-saver' EXIT; powerprofilesctl set performance
for e in v0.2.42q3s v0.2.42q4s; do
  bash $C/scripts/switch_engine.sh $e; sleep 5
  until [ "$(docker inspect --format '{{.State.Health.Status}}' strata-avalanche-strata-1)" = healthy ]; do sleep 2; done
  NES_TOKENS=400000 python3 nes_agent.py "$e" 60
done
