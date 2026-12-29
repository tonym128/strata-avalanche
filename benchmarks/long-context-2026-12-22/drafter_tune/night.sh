#!/usr/bin/env bash
# after gen.py: reading test, tap recording, training. Stops the chat for all of it and starts it again at the end, also after an error.
W=/mnt/storage/models/dflash2-tune; H=$(cd "$(dirname "$0")/.." && pwd); C=/home/tonym/Projects/strata-avalanche
trap 'cd $C && docker compose start strata; powerprofilesctl set power-saver' EXIT
powerprofilesctl set performance; (cd $C && docker compose stop strata); sleep 3; cd $H
[ "$1" = noread ] || python3 read_eval.py I2M+v42df6p50 I2M+v42dt6p50
python3 drafter_tune/dump.py $W/gen.jsonl $W/dumps
python3 drafter_tune/train.py $W/dumps $W/gen.jsonl $W/tuned --minutes ${MIN:-70} --lr ${LR:-3e-5}
P=/home/tonym/Projects/strata/build-42; [ -f $W/tuned/model.safetensors ] || exit 1
python3 -I $P/src-ours/terminal/tools/dflash2_pack.py $W/tuned/model.safetensors /mnt/storage/models/dflash2-qwen4-35b-a3b/config.json $P/dflash2/qwen4-35b-a3b-dflash2-tuned.q4_0.pack --q4_0
sleep 5; for q in v42tu6p50 v42df6p50.c v42tu6p35 v42tu6p65; do python3 drafter_eval.py run I2M+$q; done
python3 drafter_eval.py report I2M+v42df6p50.c
