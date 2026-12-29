#!/usr/bin/env bash
# temp97.sh: coding sessions at temperature 0.6, two rounds, for the safe engine (df6p50 = v0.2.42d), the live one (ds1 = v0.2.42r) and the fast reader (dpsa2)
C=/home/tonym/Projects/strata-avalanche; cd "$(dirname "$0")"; export AGENT_TEMP=0.6
while pgrep -f '[r]ead97.sh' >/dev/null; do sleep 2; done
trap 'cd $C && docker compose start strata; powerprofilesctl set power-saver' EXIT
powerprofilesctl set performance; (cd $C && docker compose stop strata); sleep 3
for r in t1 t2; do for q in v42df6p50 v42ds1 v42dpsa2; do timeout -s INT 540 python3 agent_eval.py run I2M+$q.$r; sleep 2; done; done
