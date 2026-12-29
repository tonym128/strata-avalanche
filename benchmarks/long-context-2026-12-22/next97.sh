#!/usr/bin/env bash
# next97.sh: when the coding sessions of v42ds1 are done, skip those of v42ds4 and run the rest of the gate for v42ds1
cd "$(dirname "$0")"; C=/home/tonym/Projects/strata-avalanche
while [ ! -s agent_eval/I2M+v42ds1.jsonl ]; do sleep 2; pgrep -f agent97.sh >/dev/null || break; done; sleep 4
pkill -INT -f 'agent_eval.py run I2M[+]v42ds4'; while pgrep -f '[a]gent97.sh' >/dev/null; do sleep 1; done
trap 'cd $C && docker compose start strata; powerprofilesctl set power-saver' EXIT
powerprofilesctl set performance; (cd $C && docker compose stop strata); sleep 3; q=I2M+v42ds1
python3 drafter_eval.py run $q; python3 read_eval.py $q; python3 exam_eval.py run $q
python3 exam_eval.py report I2M+v42n | grep -E 'ds1|v42n'
for q in v42dpsel v42dpatt v42dpmat; do timeout -s INT 240 python3 agent_eval.py run I2M+$q 6; done
