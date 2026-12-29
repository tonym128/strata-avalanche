#!/usr/bin/env bash
set -u
C=/home/tonym/Projects/strata-avalanche
OUT=/home/tonym/Projects/strata/benchmarks/live-checks/r9700_sweep_2026-12-27.log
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
    txt = txt.replace('STRATA_ENV="', f'STRATA_ENV="{extra} ', 1)
    # Wait: put extra at the END of STRATA_ENV so it overrides earlier values
    txt = txt.replace(f'STRATA_ENV="{extra} ', 'STRATA_ENV="', 1)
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

run_case base_start         g5 ""
run_case df2_g7_notree      g7 "STRATA_R9700_Q4_DF2_TREE=0"
run_case df2_g7_notree_c8   g7 "STRATA_R9700_Q4_DF2_TREE=0 STRATA_R9700_Q4_DF2_GEMM_WMMA_C8=1"
run_case moe_hybrid         g5 "STRATA_R9700_Q4_MOE_HYBRID=1"
run_case q8_wmma_dpp        g5 "STRATA_R9700_Q4_Q8_WMMA=1 STRATA_R9700_Q4_Q8_DPP=1"
run_case rdna_mmvq          g5 "STRATA_R9700_Q4_RDNA_MMVQ=1"
run_case attn_flash         g5 "STRATA_R9700_Q4_ATTN_FLASH=1"
run_case attn_slots_wmma    g5 "STRATA_R9700_Q4_ATTN_SLOTS_WMMA=1"
run_case attn_lanecell      g5 "STRATA_R9700_Q4_ATTN_LANECELL=1"
run_case gdn_split8         g5 "STRATA_R9700_Q4_GDN_SPLIT8=1"
run_case base_end           g5 ""
echo "=== SWEEP DONE ===" | tee -a "$OUT"
