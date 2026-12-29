#!/usr/bin/env bash
# oc_run.sh LABEL MINUTES [PROMPT]: the live engine builds the game in OpenCode, same brief and time, sandboxed: no internet, only its own folder.
# work/LABEL = project, runs/LABEL.oc.jsonl = OpenCode's events. When it stops early it is asked to go on.
cd "$(dirname "$0")"; H=$PWD; L=$1; W=$H/work/$L; S=$(mktemp -d); mkdir -p "$W" "$S/home/.config/opencode" runs
end=$(( $(date +%s) + $2 * 60 ))
cat > "$S/home/.config/opencode/opencode.json" <<'J'
{"$schema": "https://opencode.ai/config.json", "autoupdate": false, "share": "disabled", "providers": {"local": {"name": "local", "package": "@opencode/ai/providers/openai-compatible",
 "settings": {"baseURL": "http://127.0.0.1:8090/v1", "apiKey": "in-the-proxy"}, "models": {"qwen4": {"modelID": "qwen4-35b-a3b", "name": "qwen4", "limit": {"context": 131072, "output": 16000},
 "capabilities": {"tools": true, "input": ["text", "image"], "output": ["text"], "reasoning": {"supported": true}}, "compatibility": {"reasoningField": "reasoning_content"}}}}}}
J
python3 oc_proxy.py "$S/s.sock" & P=$!; trap 'kill $P; rm -r "$S"' EXIT; sleep 1
msg=${3:-"Read /kit/BRIEF.md and build the game it describes, completely. You have $2 minutes and nobody can answer questions. The file tools and nesrun.py work in /work; look at the screenshots with the read tool. Keep NOTES.md up to date."}
c=(); n=0
while left=$(( end - $(date +%s) )); [ $left -gt 30 ] && [ $n -lt 40 ]; do
  timeout $left bwrap --unshare-all --die-with-parent --new-session --clearenv --setenv PATH /usr/bin:/oc --setenv HOME /home/u --setenv OPENCODE_DISABLE_MODELS_FETCH 1 --setenv OPENCODE_DISABLE_AUTOUPDATE 1 \
    --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib /lib64 --ro-bind /etc/ld.so.cache /etc/ld.so.cache --proc /proc --dev /dev --tmpfs /tmp \
    --ro-bind "$H/kit" /kit --ro-bind /home/tonym/.opencode/bin /oc --bind "$S/home" /home/u --bind "$S/s.sock" /s.sock --bind "$W" /work --chdir /work \
    bash -c 'socat TCP-LISTEN:8090,bind=127.0.0.1,fork,reuseaddr UNIX-CONNECT:/s.sock & sleep 0.5; exec opencode run --standalone --auto --format json -m local/qwen4 "$@"' x "${c[@]}" "$msg" >> "runs/$L.oc.jsonl" 2>> "runs/$L.oc.err" < /dev/null
  echo "$(date +%T) round $n ended with $?"; n=$((n+1)); c=(--continue)
  msg="Go on: $(( (end - $(date +%s)) / 60 )) minutes left. Compare the game with every point of /kit/BRIEF.md, test it in the emulator, and fix or add what is missing."
  sleep 2
done
