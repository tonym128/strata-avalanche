#!/usr/bin/env bash
# read97.sh: can the matrix parts of the R9700 prompt family go live? repeats of the coding sessions (live setup as control), exams, one group off at a time
C=/home/tonym/Projects/strata-avalanche; cd "$(dirname "$0")"
trap 'cd $C && docker compose start strata; powerprofilesctl set power-saver' EXIT
powerprofilesctl set performance; (cd $C && docker compose stop strata); sleep 3
for q in v42dpsa.b v42ds1.b; do timeout -s INT 480 python3 agent_eval.py run I2M+$q; sleep 2; done
python3 exam_eval.py run I2M+v42dpsa
for q in v42dpsa2 v42dpsb2 v42dpsc2; do timeout -s INT 420 python3 agent_eval.py run I2M+$q; sleep 2; timeout 100 python3 read_eval.py I2M+$q; done
