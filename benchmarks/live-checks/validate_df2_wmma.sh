#!/usr/bin/env bash
set -u
C=/home/tonym/Projects/strata-avalanche
OUT=/home/tonym/Projects/strata/benchmarks/live-checks/validate_df2_wmma_2026-12-27.log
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

# 7 kinds of text against live 127.0.0.1:8090
cat <<'PY' > /tmp/kinds_live.py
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
print(f"KINDS {label:16s} " + " ".join(f"{k}={v[0]}(t={v[1]},ms={v[2]})" for k, v in res.items()), flush=True)
mean_tps = math.exp(sum(math.log(v[0]) for v in res.values()) / len(res))
mean_ms = sum(v[2] for v in res.values()) / len(res)
print(f"MEAN  {label:16s} geomean_tps={mean_tps:.1f} mean_ms/r={mean_ms:.2f}", flush=True)
PY

OFF_ALL="STRATA_R9700_Q4_DF2_TREE=0 STRATA_R9700_Q4_DF2_CHAIN=0 STRATA_R9700_Q4_DF2_SPARSE_KV=0 STRATA_R9700_Q4_DF2_HEAD_Q4=0 STRATA_R9700_Q4_DF2_VOCAB=0"

echo "=== 1. BASE (v0.2.42f) ===" | tee -a "$OUT"
python3 /tmp/kinds_live.py base 2>&1 | tee -a "$OUT"
python3 benchmarks/live-checks/live_agent_gate.py base 20 2>&1 | tee -a "$OUT"

echo "=== 2. DF2_WMMA (16G=7, extras=0) ===" | tee -a "$OUT"
switch_cfg df2w g7 "$OFF_ALL"
python3 /tmp/kinds_live.py df2_wmma 2>&1 | tee -a "$OUT"
python3 benchmarks/live-checks/live_agent_gate.py df2_wmma 20 2>&1 | tee -a "$OUT"

echo "=== 3. DF2_WMMA + NO_GEMM ===" | tee -a "$OUT"
switch_cfg df2wn g7 "$OFF_ALL STRATA_R9700_Q4_DF2_GEMM_WMMA=0"
python3 /tmp/kinds_live.py df2_wmma_nogemm 2>&1 | tee -a "$OUT"

echo "=== VALIDATE DONE ===" | tee -a "$OUT"
rm -f /tmp/kinds_live.py
