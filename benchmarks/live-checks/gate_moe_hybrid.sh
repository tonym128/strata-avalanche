#!/usr/bin/env bash
set -u
C=/home/tonym/Projects/strata-avalanche
OUT=/home/tonym/Projects/strata/benchmarks/live-checks/moe_hybrid_gate_2026-12-27.log
cleanup() {
  rm -f "$C"/.env.swp-moeh
  docker rmi strata-avalanche:swp-moeh >/dev/null 2>&1 || true
  bash "$C/scripts/switch_engine.sh" v0.2.42f >/dev/null 2>&1 || true
  powerprofilesctl set power-saver || true
}
trap cleanup EXIT
powerprofilesctl set performance || true
: > "$OUT"

# Check base first
python3 benchmarks/live-checks/live_agent_gate.py base_v0.2.42f 20 2>&1 | tee -a "$OUT"

# Switch to moe_hybrid
python3 - "$C/.env.v0.2.42f" "$C/.env.swp-moeh" <<'PY'
import sys
txt = open(sys.argv[1]).read()
lines = []
for l in txt.splitlines():
    if l.startswith('STRATA_ENV="') and l.endswith('"'):
        l = l[:-1] + ' STRATA_R9700_Q4_MOE_HYBRID=1"'
    lines.append(l)
open(sys.argv[2], "w").write('\n'.join(lines) + '\n')
PY
docker tag strata-avalanche:v0.2.42f strata-avalanche:swp-moeh
bash "$C/scripts/switch_engine.sh" swp-moeh >/dev/null 2>&1
until [ "$(docker inspect --format '{{.State.Health.Status}}' strata-avalanche-strata-1)" = healthy ]; do sleep 2; done
python3 benchmarks/live-checks/live_agent_gate.py moe_hybrid 20 2>&1 | tee -a "$OUT"
echo "=== GATE DONE ===" | tee -a "$OUT"
