#!/bin/sh
# Run five prepared fractures with private, receipt-verified strategy memory.
set -eu
test "$#" -eq 2
root=$1
assets=$2
test -s "$root/observations-05.json"
test ! -e "$root/model-games"
export PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OLLAMA_FLASH_ATTENTION=1 OLLAMA_KV_CACHE_TYPE=q4_0
export OLLAMA_NUM_PARALLEL=1 OLLAMA_HOST=127.0.0.1:11443
scripts/isolated_ollama.sh >"$root/ollama.log" 2>&1 &
service=$!
trap 'kill "$service" 2>/dev/null || true' EXIT
for attempt in $(seq 1 40); do
    sleep .25
    kill -0 "$service"
    if curl -fs "http://$OLLAMA_HOST/api/tags" >/dev/null 2>&1; then break; fi
done
for n in 1 2 3 4 5; do
    config="$root/config-$n.json"
    printf '{"agents":10,"graph":"ring","fracture":%s,"fit_noise":0.1,"decision_seconds":260}\n' "$n" >"$config"
    timeout --kill-after=2s 590 .venv/bin/python scripts/diagnostic_trial.py "$root" "$assets" "$root/model-games" "$config" --team-series --no-render --host "http://$OLLAMA_HOST"
done
.venv/bin/python scripts/render_logical_trial.py "$root/model-games" --asset "$assets/fracture-05" --workers 4
