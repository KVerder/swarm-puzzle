#!/bin/sh
# Public fixtures directory, private assets directory, new output directory, user configuration JSON.
set -eu
test "$#" -eq 4
test -s "$1/fractures.jsonl"
test -f "$4"
test ! -e "$3"
export PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OLLAMA_FLASH_ATTENTION=1 OLLAMA_KV_CACHE_TYPE=q4_0
export OLLAMA_HOST=127.0.0.1:11438
iterations=$(.venv/bin/python -c 'import json,sys; from swarm.experiment import Experiment; print(Experiment(**json.load(open(sys.argv[1]))).iterations)' "$4")
if [ -n "${SWARM_OLLAMA_SLOTS:-}" ]; then
    case "$SWARM_OLLAMA_SLOTS" in
        1|2|4) OLLAMA_NUM_PARALLEL=$SWARM_OLLAMA_SLOTS ;;
        *) echo "SWARM_OLLAMA_SLOTS must be 1, 2 or 4" >&2; exit 1 ;;
    esac
elif [ "$iterations" -gt 1 ]; then
    OLLAMA_NUM_PARALLEL=1
else
    OLLAMA_NUM_PARALLEL=$(.venv/bin/python -c 'import json,sys; from swarm.experiment import Experiment; print(min(10,Experiment(**json.load(open(sys.argv[1]))).agents))' "$4")
fi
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
# Include sequential postgame timeout retries in the outer watchdog.
# The gameplay deadline is enforced separately inside the runner.
limit=$(.venv/bin/python -c 'import json,sys; from swarm.experiment import Experiment; c=Experiment(**json.load(open(sys.argv[1]))); print(c.decision_seconds+315*((c.agents+9)//10)+140*c.agents+300)' "$4")
public=$1 private=$2 output=$3 settings=$4
run_game() {
    timeout --kill-after=2s "${limit}s" .venv/bin/python scripts/diagnostic_trial.py "$public" "$private" "$output" "$settings" --host "http://$OLLAMA_HOST" "$@" || {
        code=$?
        mkdir -p "$output"
        printf '{"status":"failed","exit_code":%d,"watchdog_seconds":%d}\n' "$code" "$limit" > "$output/failure.json"
        exit "$code"
    }
}
if [ "$iterations" -eq 1 ]; then
    run_game
else
    started=$(date +%s)
    for game in $(seq 1 "$iterations"); do
        run_game --game "$game" --no-render
    done
    label=$(printf '%02d' "$iterations")
    .venv/bin/python scripts/render_logical_trial.py "$3" --asset "$2/fracture-$label" --workers 4
    finished=$(date +%s)
    echo "$((finished - started))" > "$3/wall-seconds.txt"
fi
