#!/bin/sh
# Run once on five prepared fixtures. Each model decision names its own operands.
set -eu
test "$#" -eq 2
root=$1
assets=$2
test ! -e "$root/model-games"
test -s "$root/observations-05.json"
export PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OLLAMA_FLASH_ATTENTION=1 OLLAMA_KV_CACHE_TYPE=q4_0 OLLAMA_NUM_PARALLEL=1 OLLAMA_HOST=127.0.0.1:11440
scripts/isolated_ollama.sh >"$root/ollama.log" 2>&1 &
service=$!
trap 'kill "$service" 2>/dev/null || true' EXIT
for attempt in $(seq 1 24); do
    sleep .25
    kill -0 "$service"
    if curl -fs "http://$OLLAMA_HOST/api/tags" >/dev/null; then break; fi
done
for n in 1 2 3 4 5; do
    config="$root/config-$n.json"
    printf '{"agents":1,"graph":"empty","fracture":%s,"decision_seconds":285}\n' "$n" >"$config"
    timeout --kill-after=2s 590 .venv/bin/python scripts/diagnostic_trial.py "$root" "$assets" "$root/model-games" "$config" --solo-series --host "http://$OLLAMA_HOST"
done
