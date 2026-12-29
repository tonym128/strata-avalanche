#!/usr/bin/env bash
# fast97.sh: both exams for the fast reader v42dpsa2 (coding sessions done: 60 of 60)
C=/home/tonym/Projects/strata-avalanche; cd "$(dirname "$0")"
trap 'cd $C && docker compose start strata' EXIT
(cd $C && docker compose stop strata); sleep 3; python3 exam_eval.py run I2M+v42dpsa2
