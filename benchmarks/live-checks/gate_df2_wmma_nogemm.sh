#!/usr/bin/env bash
set -u
C=/home/tonym/Projects/strata-avalanche
OUT=/home/tonym/Projects/strata/benchmarks/live-checks/gate_df2_wmma_nogemm_2026-12-27.log

cleanup() {
  rm -f "$C"/.env.swp-*
  docker rmi $(docker images --format '{{.Repository}}:{{.Tag}}' strata-avalanche | grep '^strata-avalanche:swp-') >/dev/null 2>&1 || true
  bash "$C/scripts/switch_engine.sh" v0.2.42f >/dev/null 2>&1 || true
  powerprofilesctl set power-saver || true
}
trap cleanup EXIT

powerprofilesctl set performance || true
: > "$OUT"

switch_cfg() {
  local name="$1" mode="$2" extra="$3"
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
}

cat <<'PY' > /tmp/kinds_live2.py
import json, math, re, sys, time
sys.path.insert(0, "/home/tonym/Projects/strata/benchmarks/long-context-2026-12-22")
import drafter_eval as de
src = open('/home/tonym/Projects/strata/benchmarks/live-checks/smoke.py').read()
exec(src.split("d,s=ask(messages=[{'role':'user','content':'What is", 1)[0])
L = '/home/tonym/Projects/strata/docker/strata-qwen4/data/run/engine.log'
label = sys.argv[1]
ask(messages=[{'role': 'user', 'content': 'hi'}], max_tokens=20, **off)
res = {}
for k, ps in de.KINDS.items():
    pos = sum(1 for _ in open(L, errors='replace'))
    for p in ps:
        ask(messages=[{'role': 'user', 'content': p}], max_tokens=700, chat_template_kwargs={'enable_thinking': k == 'think'})
    time.sleep(0.5)
    t = ''.join(open(L, errors='replace').readlines()[pos:])
    g = [tuple(map(int, x)) for x in re.findall(r'tok/s\), (\d+) generated in (\d+) ms .*?drafts accepted (\d+) of (\d+)', t)]
    n, ms, a, d = map(sum, zip(*g))
    res[k] = (round(n/ms*1e3, 1), round(n/max(1,n-a), 2), round(ms/max(1,n-a), 2))
mean_tps = math.exp(sum(math.log(v[0]) for v in res.values()) / len(res))
mean_ms = sum(v[2] for v in res.values()) / len(res)
print(f"MEAN  {label:18s} geomean_tps={mean_tps:.1f} mean_ms/r={mean_ms:.2f} | " + " ".join(f"{k}={v[2]:.2f}" for k, v in res.items()), flush=True)
PY

CHAMP="STRATA_R9700_Q4_DF2_TREE=0 STRATA_R9700_Q4_DF2_CHAIN=0 STRATA_R9700_Q4_DF2_SPARSE_KV=0 STRATA_R9700_Q4_DF2_HEAD_Q4=0 STRATA_R9700_Q4_DF2_VOCAB=0 STRATA_R9700_Q4_DF2_GEMM_WMMA=0"

echo "=== ABBA 7-KIND CONFIRM ===" | tee -a "$OUT"
python3 /tmp/kinds_live2.py base_1 2>&1 | tee -a "$OUT"
switch_cfg champ1 g7 "$CHAMP"
python3 /tmp/kinds_live2.py champ_1 2>&1 | tee -a "$OUT"
python3 benchmarks/live-checks/live_agent_gate.py champ_agent 20 2>&1 | tee -a "$OUT"
echo "=== CHECK STACKING ON CHAMP ===" | tee -a "$OUT"
switch_cfg ch_skv g7 "STRATA_R9700_Q4_DF2_TREE=0 STRATA_R9700_Q4_DF2_CHAIN=0 STRATA_R9700_Q4_DF2_HEAD_Q4=0 STRATA_R9700_Q4_DF2_VOCAB=0 STRATA_R9700_Q4_DF2_GEMM_WMMA=0"
python3 /tmp/kinds_live2.py champ_skv 2>&1 | tee -a "$OUT"
switch_cfg ch_hq4 g7 "STRATA_R9700_Q4_DF2_TREE=0 STRATA_R9700_Q4_DF2_CHAIN=0 STRATA_R9700_Q4_DF2_SPARSE_KV=0 STRATA_R9700_Q4_DF2_VOCAB=0 STRATA_R9700_Q4_DF2_GEMM_WMMA=0"
python3 /tmp/kinds_live2.py champ_hq4 2>&1 | tee -a "$OUT"
switch_cfg ch_voc g7 "STRATA_R9700_Q4_DF2_TREE=0 STRATA_R9700_Q4_DF2_CHAIN=0 STRATA_R9700_Q4_DF2_SPARSE_KV=0 STRATA_R9700_Q4_DF2_HEAD_Q4=0 STRATA_R9700_Q4_DF2_GEMM_WMMA=0"
python3 /tmp/kinds_live2.py champ_voc 2>&1 | tee -a "$OUT"
switch_cfg ch_g21 g7 "$CHAMP STRATA_DF2_GEMM4=21"
python3 /tmp/kinds_live2.py champ_gemm4_21 2>&1 | tee -a "$OUT"
switch_cfg base2 g5 ""
python3 /tmp/kinds_live2.py base_2 2>&1 | tee -a "$OUT"
echo "=== ROUND 11 DONE ===" | tee -a "$OUT"
rm -f /tmp/kinds_live2.py
