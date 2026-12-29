#!/usr/bin/env bash
set -u
C=/home/tonym/Projects/strata-avalanche
OUT=/home/tonym/Projects/strata/benchmarks/live-checks/msr_sweep_r9_2026-12-27.log
AB=/home/tonym/Projects/strata/benchmarks/live-checks/ab_msr.py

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
  local mode="$2"
  local extra="$3"
  local envfile="$C/.env.swp-$name"
  python3 - "$C/.env.v0.2.42f" "$envfile" "$mode" "$extra" <<'PY'
import sys
src, dst, mode, extra = sys.argv[1:5]
txt = open(src).read()
if mode == "g7":
    txt = txt.replace("STRATA_R9700_16G=5", "STRATA_R9700_16G=7")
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

OFF_ALL="STRATA_R9700_Q4_DF2_TREE=0 STRATA_R9700_Q4_DF2_CHAIN=0 STRATA_R9700_Q4_DF2_SPARSE_KV=0 STRATA_R9700_Q4_DF2_HEAD_Q4=0 STRATA_R9700_Q4_DF2_VOCAB=0"
run_case base_1               g5 ""
run_case df2_wmma_1           g7 "$OFF_ALL"
run_case df2_wmma_2           g7 "$OFF_ALL"
run_case base_2               g5 ""
run_case df2_wmma_c8          g7 "$OFF_ALL STRATA_R9700_Q4_DF2_GEMM_WMMA_C8=1"
run_case df2_wmma_no_gemm     g7 "$OFF_ALL STRATA_R9700_Q4_DF2_GEMM_WMMA=0"
run_case gemm4_50             g5 "STRATA_DF2_GEMM4=50"
run_case gemm4_51             g5 "STRATA_DF2_GEMM4=51"
run_case gemm4_21             g5 "STRATA_DF2_GEMM4=21"
run_case gemm4_22             g5 "STRATA_DF2_GEMM4=22"
run_case gemm4_26             g5 "STRATA_DF2_GEMM4=26"
run_case base_3               g5 ""
echo "=== MSR R9 DONE ===" | tee -a "$OUT"
