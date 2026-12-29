#!/usr/bin/env bash
set -u
C=/home/tonym/Projects/strata-avalanche
OUT=/home/tonym/Projects/strata/benchmarks/live-checks/r9700_sweep_r4_2026-12-27.log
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

run_case() {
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
  python3 "$AB" "$name" 2>&1 | tee -a "$OUT"
  docker rmi "strata-avalanche:swp-$name" >/dev/null 2>&1 || true
  rm -f "$envfile"
}

run_case base_1       ""
run_case moeh_hc_1    "STRATA_R9700_Q4_MOE_HYBRID=1 STRATA_HC_PERSIST=1"
run_case moeh_hc_2    "STRATA_R9700_Q4_MOE_HYBRID=1 STRATA_HC_PERSIST=1"
run_case base_2       ""
run_case moeh_only_1  "STRATA_R9700_Q4_MOE_HYBRID=1"
run_case moeh_hc_gd   "STRATA_R9700_Q4_MOE_HYBRID=1 STRATA_HC_PERSIST=1 STRATA_GDN_DEFERRED=1"
run_case moeh_hc_gp   "STRATA_R9700_Q4_MOE_HYBRID=1 STRATA_HC_PERSIST=1 STRATA_GRAPH_PRIO=1"
run_case moeh_wmma    "STRATA_R9700_Q4_MOE_HYBRID=1 STRATA_HC_PERSIST=1 STRATA_R9700_Q4_MOE_WMMA=1 STRATA_R9700_Q4_MOE_WMMA_MIN_E=48"
run_case base_3       ""
echo "=== ROUND 4 DONE ===" | tee -a "$OUT"
