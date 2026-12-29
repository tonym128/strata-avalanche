#!/usr/bin/env bash
# gate97.sh SETTING: reading speed, coding sessions, both exams, a repeat of the speed test; chat stopped meanwhile
q=I2M+$1; C=/home/tonym/Projects/strata-avalanche; cd "$(dirname "$0")"
trap 'cd $C && docker compose start strata; powerprofilesctl set power-saver' EXIT
powerprofilesctl set performance; (cd $C && docker compose stop strata); sleep 3
python3 read_eval.py $q; python3 agent_eval.py run $q; python3 exam_eval.py run $q; python3 drafter_eval.py run $q.b
python3 agent_eval.py report $q; python3 exam_eval.py report I2M+v42n
