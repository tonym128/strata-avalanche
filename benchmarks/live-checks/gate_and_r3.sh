#!/usr/bin/env bash
set -u
C=/home/tonym/Projects/strata-avalanche
OUT=/home/tonym/Projects/strata/benchmarks/live-checks/gate_and_r3_2026-12-27.log
AB=/home/tonym/Projects/strata/benchmarks/live-checks/ab.py

cleanup() {
  rm -f "$C"/.env.swp-*
  docker rmi $(docker images --format '{{.Repository}}:{{.Tag}}' strata-avalanche | grep '^strata-avalanche:swp-') >/dev/null 2>&1 || true
  bash "$C/scripts/switch_engine.sh" v0.2.42f >/dev/null 2>&1 || true
  powerprofilesctl set power-saver || true
}
trap cleanup EXIT

powerprofilesctl set performance || true
: > "$OUT"

switch_with_extra() {
  local name="$1"
  local extra="$2"
  local envfile="$C/.env.swp-$name"
  python3 - "$C/.env.v0.2.42f" "$envfile" "$extra" <<'PY'
import sys
src, dst, extra = sys.argv[1:4]
txt = open(src).read()
if extra:
    lines = []
    for l in txt.splitlines():
        if l.startswith('STRATA_ENV="') and l.endswith('"'):
            l = l[:-1] + ' ' + extra + '"'
        lines.append(l)
    txt = '\n'.join(lines) + '\n'
open(dst, "w").write(txt)
PY
  docker tag strata-avalanche:v0.2.42f "strata-avalanche:swp-$name"
  bash "$C/scripts/switch_engine.sh" "swp-$name" >/dev/null 2>&1
  until [ "$(docker inspect --format '{{.State.Health.Status}}' strata-avalanche-strata-1)" = healthy ]; do sleep 2; done
}

# 1. 20-task coding gate: base vs moe_hybrid
echo "=== CODING GATE (20 tasks, greedy) ===" | tee -a "$OUT"
python3 benchmarks/live-checks/live_agent_gate.py base_v0.2.42f 20 2>&1 | tee -a "$OUT"
switch_with_extra moeh "STRATA_R9700_Q4_MOE_HYBRID=1"
python3 benchmarks/live-checks/live_agent_gate.py moe_hybrid 20 2>&1 | tee -a "$OUT"

# 2. Round 3 speed sweep on new verify.cpp opt-in flags
echo "=== ROUND 3 SWEEP (ab.py) ===" | tee -a "$OUT"
python3 "$AB" moeh_ab 2>&1 | tee -a "$OUT"
switch_with_extra gprio "STRATA_GRAPH_PRIO=1"
python3 "$AB" graph_prio 2>&1 | tee -a "$OUT"
switch_with_extra hcper "STRATA_HC_PERSIST=1"
python3 "$AB" hc_persist 2>&1 | tee -a "$OUT"
switch_with_extra gdndef "STRATA_GDN_DEFERRED=1"
python3 "$AB" gdn_deferred 2>&1 | tee -a "$OUT"
switch_with_extra moeh_gp "STRATA_R9700_Q4_MOE_HYBRID=1 STRATA_GRAPH_PRIO=1"
python3 "$AB" moeh_graph_prio 2>&1 | tee -a "$OUT"
switch_with_extra moeh_hc "STRATA_R9700_Q4_MOE_HYBRID=1 STRATA_HC_PERSIST=1"
python3 "$AB" moeh_hc_persist 2>&1 | tee -a "$OUT"
switch_with_extra base_end ""
python3 "$AB" base_end 2>&1 | tee -a "$OUT"
echo "=== GATE + R3 DONE ===" | tee -a "$OUT"
