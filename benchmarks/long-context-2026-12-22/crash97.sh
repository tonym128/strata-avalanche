#!/usr/bin/env bash
# crash97.sh ENGINE MINUTES: mixed load on a live engine until the first "Illegal opcode" fault or the time is up
C=/home/tonym/Projects/strata-avalanche; cd "$(dirname "$0")"; T0=$(date '+%F %T')
bash $C/scripts/switch_engine.sh $1 >/dev/null 2>&1; sleep 5
until [ "$(docker inspect --format '{{.State.Health.Status}}' strata-avalanche-strata-1)" = healthy ]; do sleep 2; done
s=$(date +%s); python3 soak.py $2 > crash_$1.log 2>&1 & P=$!
n=0; while kill -0 $P 2>/dev/null; do n=$(journalctl -k --since "$T0" --no-pager | grep -c bad_op_irq); [ $n -gt 0 ] && { kill $P; break; }; sleep 3; done
echo "$1: faults $n after $(( $(date +%s) - s )) s, $(grep -c free crash_$1.log) jobs"
