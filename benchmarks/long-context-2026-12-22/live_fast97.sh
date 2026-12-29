#!/usr/bin/env bash
# live_fast97.sh: the fast reader live as v0.2.42f: checks, speed, 62k reading, long documents, 15-minute soak
S=/home/tonym/Projects/strata/benchmarks/live-checks; cd "$(dirname "$0")"
bash /home/tonym/Projects/strata-avalanche/scripts/switch_engine.sh v0.2.42f; sleep 5
until [ "$(docker inspect --format '{{.State.Health.Status}}' strata-avalanche-strata-1)" = healthy ]; do sleep 2; done
python3 $S/smoke.py; python3 $S/ab.py v0.2.42f; python3 $S/long.py
grep -a 'tok/s), ' /home/tonym/Projects/strata/docker/strata-qwen4/data/run/engine.log | tail -12
python3 soak.py ${1:-15} > soak_v0.2.42f.log 2>&1; tail -1 soak_v0.2.42f.log; grep BAD soak_v0.2.42f.log
