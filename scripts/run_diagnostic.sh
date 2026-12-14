#!/bin/sh
# Public fixtures directory, private assets directory, new output directory, user configuration JSON.
set -eu
test "$#" -eq 4
test -s "$1/fractures.jsonl"
test -f "$4"
test ! -e "$3"
export PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OLLAMA_FLASH_ATTENTION=1 OLLAMA_KV_CACHE_TYPE=q4_0
export OLLAMA_HOST=127.0.0.1:11438
OLLAMA_NUM_PARALLEL=$(.venv/bin/python -c 'import json,sys; from swarm.experiment import Experiment; print(min(10,Experiment(**json.load(open(sys.argv[1]))).agents))' "$4")
export OLLAMA_NUM_PARALLEL
exec 9>"${SWARM_WORKBENCH_LOCK:-$1/.diagnostic-gpu.lock}"
flock -n 9 || { echo "A diagnostic is already running." >&2; exit 1; }
scripts/isolated_ollama.sh >"$3-service.log" 2>&1 &
service_pid=$!
trap 'kill "$service_pid" 2>/dev/null || true' EXIT
ok=0
for attempt in $(seq 1 24); do
    sleep 0.25
    kill -0 "$service_pid"
    if curl -fsS "http://$OLLAMA_HOST/api/tags" >/dev/null 2>&1; then ok=1; break; fi
done
test "$ok" -eq 1
# Allow for both 140s notebook phases, an in-flight batch and rendering.
limit=$(.venv/bin/python -c 'import json,sys; from swarm.experiment import Experiment; c=Experiment(**json.load(open(sys.argv[1]))); print(c.decision_seconds+315*((c.agents+9)//10)+300)' "$4")
timeout --kill-after=2s "${limit}s" .venv/bin/python scripts/diagnostic_trial.py "$1" "$2" "$3" "$4" --host "http://$OLLAMA_HOST" || {
    code=$?
    mkdir -p "$3"
    printf '{"status":"failed","exit_code":%d,"watchdog_seconds":%d}\n' "$code" "$limit" > "$3/failure.json"
    exit "$code"
}
