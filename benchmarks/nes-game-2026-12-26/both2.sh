#!/usr/bin/env bash
# both.sh MINUTES: v0.2.42r, then v0.2.42d build the game, after temp97.sh. Leaves v0.2.42d live.
C=/home/tonym/Projects/strata-avalanche; cd "$(dirname "$0")"
while pgrep -f "[q]ueue.sh|[f]ast97.sh" >/dev/null; do sleep 3; done
trap 'powerprofilesctl set power-saver' EXIT; powerprofilesctl set performance
for e in v0.2.42r v0.2.42d; do
  bash $C/scripts/switch_engine.sh $e; sleep 5
  until [ "$(docker inspect --format '{{.State.Health.Status}}' strata-avalanche-strata-1)" = healthy ]; do sleep 2; done
  docker inspect --format '{{.Image}}' strata-avalanche-strata-1; python3 nes_agent.py "$e" "$1"
done
