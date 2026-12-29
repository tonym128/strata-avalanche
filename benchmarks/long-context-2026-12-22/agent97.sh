#!/usr/bin/env bash
# agent97.sh SETTING...: coding sessions only, chat stopped; a setting is cut off after 8 minutes
C=/home/tonym/Projects/strata-avalanche; cd "$(dirname "$0")"
trap 'cd $C && docker compose start strata; powerprofilesctl set power-saver' EXIT
powerprofilesctl set performance; (cd $C && docker compose stop strata); sleep 3
for q in "$@"; do timeout -s INT 480 python3 agent_eval.py run I2M+$q; sleep 3; done
