#!/usr/bin/env bash
set -u
C=/home/tonym/Projects/strata-avalanche
OUT=/home/tonym/Projects/strata/benchmarks/live-checks/msr_sweep_r7_2026-12-27.log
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

run_case base_1               ""
run_case hc_persist           "STRATA_HC_PERSIST=1"
run_case graph_prio           "STRATA_GRAPH_PRIO=1"
run_case gdn_deferred         "STRATA_GDN_DEFERRED=1"
run_case hc_q8                "STRATA_HC_Q8=1"
run_case l2_pf_1              "STRATA_L2_PF=1"
run_case fuse_head_gr         "STRATA_FUSE_HEAD_GR=1"
run_case gdn_split8           "STRATA_R9700_Q4_GDN_SPLIT8=1"
run_case gdn_split            "STRATA_R9700_Q4_GDN_SPLIT=1"
run_case pack_s8              "STRATA_R9700_Q4_PACK_S8=1"
run_case attn_dpp_off         "STRATA_R9700_Q4_ATTN_DPP=0"
run_case attn_wmma_off        "STRATA_R9700_Q4_ATTN_WMMA=0"
run_case moe_lds8_off         "STRATA_R9700_Q4_MOE_LDS8=0"
run_case moe_gu8_off          "STRATA_R9700_Q4_MOE_GU8=0"
run_case sh_wmma_off          "STRATA_R9700_Q4_SH_WMMA=0"
run_case vhead_off            "STRATA_R9700_Q4_VHEAD=0"
run_case base_2               ""
echo "=== MSR R7 DONE ===" | tee -a "$OUT"
