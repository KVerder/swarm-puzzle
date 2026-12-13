# Swarm puzzle

LLM agent swarms on static communication networks reassemble a broken 3D vase. The experiment measures how network topology (ring, small-world, scale-free, random, complete) affects the speed, token cost and quality of collective problem-solving.

![exploded 30-shard puzzle](docs/exploded_30.png)

**Status:** built and tested: fracture pipeline, world engine, communication layer (neighbour-only messages, shared token budget), scoring, logs with exact replay, process metrics, a persistent fit cache, a replay viewer, rule-based baselines and an evidence-pooling gossip agent with a first topology sweep (131 tests). First result: pooling lets connected swarms solve at noise levels where silent agents place nothing; what matters is agent degree, not edge count (details in `WORKLOG.md`, 2026-12-10). Next: the LLM agent harness, after the design decisions listed in `TASKS.md`.
- `BUILD_PLAN.md`: design
- `WORKLOG.md`: everything built, measured and fixed, with numbers
- `TASKS.md`: open work

Asset: [Antique Ceramic Vase 01](https://polyhaven.com/a/antique_ceramic_vase_01) by James Ray Cock, Poly Haven, CC0.

## V2 agent trials

Run the full-action, physics-free pilot with `scripts/paired_trials.py`. The agents choose their own actions and face IDs. The private verifier checks each attempted placement. All comparisons, movement, requests, messages and model decisions are logged. Three agents write a strategy before and after each of ten fractures. A matched control starts every new fracture with empty prior memory. Only the last trial per condition is rendered.

From the repository root, start Ollama with the recorded `mistral:latest` build. Use a new results directory and a private directory outside the checkout. The example assumes Ollama is listening on its default port.

```sh
export PYTHONPATH=.
RESULTS=runs/llm/my-v2-pilot
PRIVATE=$(mktemp -d /var/tmp/swarm-v2-XXXXXX)
.venv/bin/python scripts/paired_trials.py "$RESULTS" "$PRIVATE" --prepare --seed-base 71000
timeout --kill-after=3s 1797s .venv/bin/python scripts/paired_trials.py "$RESULTS" "$PRIVATE" --host http://127.0.0.1:11434 --trial-seconds 68
.venv/bin/python scripts/check_paired_trials.py "$RESULTS" "$PRIVATE"
```

The earlier physical runner implements the original game rules, including removable placements. The event-driven v2 pilot uses exact permanent placement checks. The shared movement limits, matched physical replay, design decisions and remaining parity checks are documented in [the design log](docs/LOGICAL_TRIAL_DESIGN.md). The [wall-clock cohort and final replays](results/v2/wall-only/) include the agent prompts, responses and scores. The [experiment review](docs/EXPERIMENT_REVIEW.md) explains the stationary shards, the comparison protocol and which conclusions this design supports. The [12-turn cohort](results/v2/) is also archived.

## Setup
```bash
uv sync
uv run pytest            # ~125 tests, ~3 min
```

## Use
```bash
# fracture the vase: 100 shards, uniform sizes, seed 1 -> build/p100_h0_s1/
uv run python scripts/build_assets.py --n 100 --het 0 --seed 1

# stress-test the pipeline (invariants for every build)
uv run python scripts/stress_assets.py --n 30 100 --het 0 0.9 --seeds 3

# rule-based calibration sweep (no communication), full JSONL log per run
uv run python scripts/calibrate.py --puzzle build/p100_h0_s1 --agents 1 10 --noise 0.1 0.2

# replay a run log and render its final state (red = wrongly placed, green = anchors)
uv run python scripts/render_run.py runs/calibration/<run>.jsonl build/p30_h0_s1 out.png

# export a self-contained HTML replay viewer (tick slider, colour modes)
uv run python scripts/export_viewer.py runs/calibration/<run>.jsonl build/p30_h0_s1 replay.html

# end-to-end check: oracle must be perfect on every build
uv run python scripts/oracle_sweep.py --n 30 100 --het 0 0.9 --seeds 2
uv run python scripts/topology_sweep.py --puzzle build/p100_h0_s1 --noise 0.2 0.3 --z 2 --seeds 0 1 2
uv run python scripts/sweep_report.py runs/sweep1/summary.jsonl
uv run python scripts/physical_run.py --puzzle build/p30_h0_s1 --agents 10 --graph complete --seconds 60 --out runs/physical/demo
```

```python
import networkx as nx
from swarm.asset import load_puzzle
from swarm.engine import World, EngineConfig
from swarm.baselines import GreedyAgent, run
from swarm.runlog import RunLogger

pz = load_puzzle("build/p100_h0_s1")
w = World(pz, nx.watts_strogatz_graph(10, 4, 0.1), EngineConfig(noise_sigma=0.1))
log = RunLogger("runs/demo.jsonl", w)
print(run(w, GreedyAgent(), max_ticks=2000, logger=log))
```

## How it works
| module | role |
|---|---|
| `swarm/asset.py` | Voronoi fracture with seeds on the wall mid-surface; planar fracture faces; ground-truth adjacency; anchors; random local frames and shuffled ids, faces and triangles (no leakage) |
| `swarm/fit.py`, `geometry.py` | face-against-face alignment (coarse rotation search plus multi-start symmetric ICP); score = geometry × area ratio × seam-colour agreement |
| `swarm/engine.py` | synchronous ticks; `fit`, `request/accept/decline_compare`, `give`, `snap`, `remove`, `wait`; scope and neighbour rules; per-agent deterministic noise; collision check; messages to graph neighbours with a shared token budget, per-message cap and rate limit |
| `swarm/scoring.py` | adjacency accuracy (primary), correct/wrong placements, silhouette IoU, SSIM |
| `swarm/runlog.py` | JSONL logs (header with config, graph, ownership, code version; every action and result; per-tick state digests) and exact replay |
| `swarm/analysis.py` | from a log alone: correct/wrong over time, t50/t90, removals, gives, joint compares, messages per edge, tokens |
| `swarm/fitcache.py` | per-puzzle SQLite cache of fit results, shared across runs and processes; results bit-identical |
| `swarm/baselines.py` | oracle (100 %), random (floor), greedy and sharing rule-based agents, runner |
| `swarm/pooling.py` | evidence-pooling gossip agent: shares noisy readings as text messages, asks neighbours for second opinions, snaps on a pooled confidence bound |
| `scripts/topology_sweep.py`, `sweep_report.py` | same agents, different communication graphs; summary table |
| `swarm/physics.py`, `physrun.py` | physical time: PyBullet table, every action is a motion whose duration comes from distance and speed limits; timed runs (e.g. 60 s) rendered to MP4 |
| `scripts/physical_run.py` | one timed, rendered physical run |
| `scripts/export_viewer.py` | one-file HTML replay of a run (three.js) |
| `scripts/physical_sweep.py`, `plot_results.py` | timed physical runs across graphs/noise/seeds; figures (time series with 95 % CIs) and rank tests → `docs/figures/<sweep>/` |
| `scripts/qwen_bench.py`, `prompt_sensitivity.py` | local-model settings benchmark; same-content prompt rewordings vs chosen actions |
| `scripts/ollama_check.py` | checks that a local Ollama model can play: one real observation → one tool call → run in the engine (guide: `docs/OLLAMA_GUIDE.md`) |

Agent rules: each agent holds shards and acts only on its own. Comparing two edges is a physical act: one comparison at a time, and it costs ticks. An agent can compare a held shard against another held shard or a placed one, or, through a joint compare with a graph neighbour, against the neighbour's held shard or (as a second opinion) a placed shard. Face sizes are perceived with per-agent noise, like fit scores. Shards can be given to graph neighbours. `snap` solves the exact pose from geometry and rejects collisions.

![Physical run, textured, 60 fps](docs/physical_textured_60fps.png)
*Physical run (PyBullet), 60 s: table with the communication graph (left), vase close-up (right). Videos (10× speed, max 1 min): `docs/physical_10x_solved_95s.mp4`, `docs/physical_600s_as_60s.mp4`. Earlier real-time videos: `docs/physical_textured_60fps.mp4` (textured, 60 fps, message beads), `docs/physical_p30_a10_complete.mp4` (60 s run, earlier flat rendering). Code guide: `docs/CODE_GUIDE.md`. Rules plan: `docs/RULES_PLAN.md`.*

![30 shards, 10 silent greedy agents, noise 0.3](docs/example_run_noise0.3.png)
*30 shards, 10 greedy agents with no communication, noise σ = 0.3: 14 correct, 12 wrong (red), anchors green.*
