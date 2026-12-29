S=/home/tonym/Projects/strata/benchmarks/live-checks; L=/home/tonym/Projects/strata/docker/strata-qwen4/data/run/engine.log
bash /home/tonym/Projects/strata-avalanche/scripts/switch_engine.sh v0.2.42f256; sleep 5
until [ "$(docker inspect --format '{{.State.Health.Status}}' strata-avalanche-strata-1)" = healthy ]; do sleep 2; done
python3 $S/smoke.py | cut -c1-120; python3 $S/ab.py f256
(m=999999; while :; do f=$(( ($(cat /sys/class/drm/card*/device/mem_info_vram_total | sort -n | tail -1) - $(cat /sys/class/drm/card*/device/mem_info_vram_used | sort -n | tail -1)) / 1048576 )); [ $f -lt $m ] && { m=$f; echo $m > $S/minfree; }; sleep 0.3; done) & P=$!
python3 $S/long256.py; kill $P; echo "least free MiB $(cat $S/minfree)"
grep -a 'prompt [0-9]* tokens' $L | tail -3 | cut -c1-230; grep -aE 'experts? .*(cache|VRAM)|not fit|too (big|large)' $L | tail -4 | cut -c1-230
