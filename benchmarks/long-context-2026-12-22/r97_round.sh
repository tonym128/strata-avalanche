#!/usr/bin/env bash
# r97_round.sh SETTING...: drafter_eval on each with the chat stopped; chat and power profile come back at the end, also after an error
C=/home/tonym/Projects/strata-avalanche; cd "$(dirname "$0")"
trap 'cd $C && docker compose start strata; powerprofilesctl set power-saver' EXIT
powerprofilesctl set performance; (cd $C && docker compose stop strata); sleep 3
for q in "$@"; do timeout 150 python3 drafter_eval.py run I2M+$q 2>&1 | tail -2 | cut -c1-300; grep -aiE 'r9700|refus|out of memory|fail' code_eval/I2M+$q.engine.log | sort -u | head -5 | cut -c1-200; done
