#!/bin/sh
# Usage: scripts/run_matched_assembly.sh RESULTS_DIR PRIVATE_ASSET_DIR
set -eu
if [ "$#" -ne 2 ]; then
    echo "Usage: $0 RESULTS_DIR PRIVATE_ASSET_DIR" >&2
    exit 2
fi
results_dir=$1
private_assets=$2
test -s "$results_dir/fractures.jsonl"
test -d "$private_assets"
export PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OLLAMA_NUM_PARALLEL=10
export OLLAMA_KV_CACHE_TYPE="${OLLAMA_KV_CACHE_TYPE:-q8_0}" OLLAMA_FLASH_ATTENTION=1 OLLAMA_HOST=127.0.0.1:11436
scripts/isolated_ollama.sh >"$results_dir/ollama.log" 2>&1 &
service_pid=$!
trap 'kill "$service_pid" 2>/dev/null || true' EXIT
# Refuse an occupied port even if an unrelated Ollama process responds to the health check.
ready=0
for attempt in $(seq 1 20); do
    sleep 0.25
    kill -0 "$service_pid"
    if curl -fsS "http://$OLLAMA_HOST/api/tags" >/dev/null 2>&1; then
        ready=1
        break
    fi
done
test "$ready" -eq 1
timeout --kill-after=2s 12000s .venv/bin/python scripts/paired_trials.py \
    "$results_dir" "$private_assets" --host "http://$OLLAMA_HOST" --agents 10 \
    --graph ring --trial-seconds "${SWARM_PRACTICE_SECONDS:-32}" --final-seconds "${SWARM_FINAL_SECONDS:-180}" --summary-mode "${SWARM_SUMMARY_MODE:-natural}" --request-revision "${SWARM_REQUEST_REVISION:-2}"
