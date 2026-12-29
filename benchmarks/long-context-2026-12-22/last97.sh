#!/usr/bin/env bash
# last97.sh: after the soak, coding sessions and reading speed with only the matrix parts of the prompt family
C=/home/tonym/Projects/strata-avalanche; cd "$(dirname "$0")"
while pgrep -f '[s]oak.py 15' >/dev/null; do sleep 3; done
trap 'cd $C && docker compose start strata; powerprofilesctl set power-saver' EXIT
powerprofilesctl set performance; (cd $C && docker compose stop strata); sleep 3
timeout -s INT 600 python3 agent_eval.py run I2M+v42dpsa; timeout 120 python3 read_eval.py I2M+v42dpsa
