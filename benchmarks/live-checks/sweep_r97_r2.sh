#!/usr/bin/env bash
set -u
C=/home/tonym/Projects/strata-avalanche
OUT=/home/tonym/Projects/strata/benchmarks/live-checks/r9700_sweep_r2_2026-12-27.log
AB=/home/tonym/Projects/strata/benchmarks/live-checks/ab.py

cleanup() {
  rm -f "$C"/.env.swp-*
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
    lines = txt.splitlines()
    out = []
    for l in lines:
        if l.startswith('STRATA_ENV="') and l.endswith('"'):
            l = l[:-1] + ' ' + extra + '"'
        out.append(l)
    txt = '\n'.join(out) + '\n'
open(dst, "w").write(txt)
PY

  docker tag strata-avalanche:v0.2.42f "strata-avalanche:swp-$name"
  if ! bash "$C/scripts/switch_engine.sh" "swp-$name" >/dev/null 2>&1; then
    echo "$name SWITCH_FAILED" | tee -a "$OUT"
    return
  fi
  local waited=0
  while [ "$(docker inspect --format '{{.State.Health.Status}}' strata-avalanche-strata-1 2>/dev/null || echo bad)" != "healthy" ]; do
    sleep 2
    waited=$((waited + 2))
    if [ $waited -ge 150 ]; then
      echo "$name UNHEALTHY_TIMEOUT" | tee -a "$OUT"
      return
    fi
  done
  python3 "$AB" "$name" 2>&1 | tee -a "$OUT" || echo "$name AB_FAILED" | tee -a "$OUT"
  docker rmi "strata-avalanche:swp-$name" >/dev/null 2>&1 || true
  rm -f "$envfile"
}

run_case base_1          ""
run_case moe_hybrid_1    "STRATA_R9700_Q4_MOE_HYBRID=1"
run_case moe_hybrid_2    "STRATA_R9700_Q4_MOE_HYBRID=1"
run_case base_2          ""
run_case gdn_split8_1    "STRATA_R9700_Q4_GDN_SPLIT8=1"
run_case moe_plus_gdn    "STRATA_R9700_Q4_MOE_HYBRID=1 STRATA_R9700_Q4_GDN_SPLIT8=1"
run_case moe_tc_min8     "STRATA_R9700_Q4_MOE_TC_MIN_N=8"
run_case moe_tc_min6     "STRATA_R9700_Q4_MOE_TC_MIN_N=6"
run_case win_tc_min4     "STRATA_R9700_Q4_WIN_TC_MIN_N=4"
run_case win_ns1         "STRATA_R9700_Q4_WIN_NS=1"
run_case base_3          ""
echo "=== ROUND 2 DONE ===" | tee -a "$OUT"
