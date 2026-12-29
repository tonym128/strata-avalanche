#!/usr/bin/env bash
set -u
C=/home/tonym/Projects/strata-avalanche
OUT=/home/tonym/Projects/strata/benchmarks/live-checks/xxs1_sweep_2026-12-27.log
AB=/home/tonym/Projects/strata/benchmarks/live-checks/ab.py
TMPD=$(mktemp -d)

cleanup() {
  rm -rf "$TMPD" "$C"/.env.swp-*
  docker rmi $(docker images --format '{{.Repository}}:{{.Tag}}' strata-avalanche | grep '^strata-avalanche:swp-') >/dev/null 2>&1 || true
  bash "$C/scripts/switch_engine.sh" v0.2.42f >/dev/null 2>&1 || true
  powerprofilesctl set power-saver || true
}
trap cleanup EXIT

# Build lightweight overlay image with our new strata-xxs1 binary
cp /home/tonym/Projects/strata/build-42/bin/strata-xxs1 "$TMPD/strata"
cat <<'DOCKER' > "$TMPD/Dockerfile"
FROM strata-avalanche:v0.2.42f
COPY strata /opt/strata/engine/strata
DOCKER
docker build -t strata-avalanche:xxs1 "$TMPD" >/dev/null 2>&1 || { echo "DOCKER_BUILD_FAILED"; exit 1; }

powerprofilesctl set performance || true
: > "$OUT"

run_case() {
  local name="$1"
  local img="$2"
  local extra="$3"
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
  docker tag "$img" "strata-avalanche:swp-$name"
  bash "$C/scripts/switch_engine.sh" "swp-$name" >/dev/null 2>&1
  until [ "$(docker inspect --format '{{.State.Health.Status}}' strata-avalanche-strata-1)" = healthy ]; do sleep 2; done
  python3 "$AB" "$name" 2>&1 | tee -a "$OUT"
  docker rmi "strata-avalanche:swp-$name" >/dev/null 2>&1 || true
  rm -f "$envfile"
}

run_case base_start       strata-avalanche:xxs1 ""
run_case moeh_hc_gp       strata-avalanche:xxs1 "STRATA_R9700_Q4_MOE_HYBRID=1 STRATA_HC_PERSIST=1 STRATA_GRAPH_PRIO=1"
run_case xxs_only         strata-avalanche:xxs1 "STRATA_R9700_Q4_MOE_HYBRID_XXS=1"
run_case xxs_moeh         strata-avalanche:xxs1 "STRATA_R9700_Q4_MOE_HYBRID=1 STRATA_R9700_Q4_MOE_HYBRID_XXS=1"
run_case xxs_moeh_hc_gp_1 strata-avalanche:xxs1 "STRATA_R9700_Q4_MOE_HYBRID=1 STRATA_R9700_Q4_MOE_HYBRID_XXS=1 STRATA_HC_PERSIST=1 STRATA_GRAPH_PRIO=1"
run_case xxs_moeh_hc_gp_2 strata-avalanche:xxs1 "STRATA_R9700_Q4_MOE_HYBRID=1 STRATA_R9700_Q4_MOE_HYBRID_XXS=1 STRATA_HC_PERSIST=1 STRATA_GRAPH_PRIO=1"
run_case base_end         strata-avalanche:xxs1 ""
echo "=== XXS1 SWEEP DONE ===" | tee -a "$OUT"
