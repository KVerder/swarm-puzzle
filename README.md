# Swarm puzzle

**[V3.1 simulator and experiment protocol](docs/design-v3.1/run.md)** · [Agent guide](agents/v3/README.md) · [Local model setup](docs/design-v3.1/model.md) · [Harness review and controls](results/v3.1/review/README.md) · [Power analysis](docs/design-v3.1/power.md)

Does changing who can talk and transfer pieces change a team's chance of finishing the vase? The V3.1 runner pairs four 14-player networks on identical 45-piece fractures. Players can work and send a packet simultaneously. Receiving is passive. A second clock charges for physical handling. The scripted experiment works offline. Gemma 4 12B passed the [128-game pilot](results/v3.1/gemma12b-qualification/README.md). See the [registration draft](docs/design-v3.1/registration-draft.md) before running a confirmation study.

```sh
uv sync --frozen
source .venv/bin/activate
python -m swarm.v3 prepare runs/example-v31 --seed 315031 --controller relay
python -m swarm.v3 run runs/example-v31
python -m swarm.v3 verify runs/example-v31 --redraw
```

Use a fresh directory. The default controller is a deterministic script. The [earlier feasibility study](docs/design-v3.1/README.md), [PDF](docs/design-v3.1/Vase-study-V3.1.pdf) and [data](results/v3.1/README.md) cover the reduced task. The full runner keeps those results separate.

## Earlier team protocol and GUI

[V2 team protocol and matched network runner](docs/TEAM_HARNESS.md) · [Agent harness sources](docs/HARNESS_SOURCES.md) · [Performance measurements and test protocol](docs/TEAM_PERFORMANCE.md)

LLM agent swarms on static communication networks reassemble a broken 3D vase. The experiment measures how network topology (ring, small-world, scale-free, random, complete) affects the speed, token cost and quality of collective problem-solving.

**Which player is making decisions?** The matched network CLI defaults to `--policy first`, a script that picks the first available worksheet candidate in inventory order. Use `--policy model` for an LLM. It runs a [ten-game solo qualification](docs/TEAM_HARNESS.md#solo-qualification-for-network-comparisons) before collecting network results.

The [team player guide](agents/team/README.md) supplies the instructions for new team runs and their solo qualification. It covers scoring, evidence, parallel work and private strategy notes. [Inspect the delivered prompt or test order sensitivity](docs/TEAM_HARNESS.md#team-player-guide). The [five-game solo manual](agents/solo/README.md) belongs to the separate priced solo experiment.

![exploded 30-shard puzzle](docs/exploded_30.png)

The matched network study compares the fraction of loose pieces attached under a fixed budget. The iterated workbench scores time to finish the last vase. Both record token use. The [JSON action contract](docs/ACTION_CONTRACT.md) defines model commands, graph-local requests and environment receipts. Archived studies include rule-based agents with different mechanics and scoring.

- `BUILD_PLAN.md`: design
- `WORKLOG.md`: everything built, measured and fixed, with numbers
- `TASKS.md`: open work

Asset: [Antique Ceramic Vase 01](https://polyhaven.com/a/antique_ceramic_vase_01) by James Ray Cock, Poly Haven, CC0.

## Local experiment workbench

From the repository root, run:

```sh
./gui
```

The launcher uses uv to sync the locked Python environment and opens the workbench in your default browser. On a headless machine, use `./gui --no-open` and open the URL printed in the terminal. Ctrl+C stops the server. A fresh checkout needs uv; an existing project virtual environment also works when uv is unavailable.

For access from another device on your tailnet, start the workbench with `./gui --tailscale --no-open` and open the printed **Tailnet GUI** link on that device. Devices permitted to reach this PC on TCP port 8765 can use the experiment controls and stream replays. The local and remote views share the same runner.

The GUI opens with the five-game Mistral experiment selected. Click **Run experiment** for 10 agents on a ring, 45 shards (three anchors and 42 loose pieces), strategy memory enabled and a 260-second decision window per game. Each iteration starts with a different fracture. With **Strategy memory** selected, each agent reads its own verified notebook before the next game. With it cleared, each agent starts every game with a blank notebook. Both settings save plans, action logs and reflections for all games.

During play, **Live assembly** shows the current fracture and communication graph. Dots follow delivered messages, blue lines flash for comparisons, and orange lines flash for exact fit attempts. The three dark segments are anchors. Each orange segment represents one confirmed placement, including members of a group attached together. Segment positions are schematic and stay fixed throughout a game.

**Fixture and timing** lets you set a real-time budget and an optional shared simulated-time limit. With both set, the real-time budget includes planning and closes decision admission. The simulator counts physical actions that finish by the simulated limit. Concurrent actions overlap on the shared clock. Logs, postgame reflections and the final render are saved separately from scored play.

Only the last game determines the experiment score. Once rendering finishes, click **Watch final 3D replay**. The video also stays in **Final 3D replays**. An unfinished vase still gets a replay.

For a hub-forming network, select **Barabási–Albert (preferential attachment)**. The workbench chooses the number of links each arriving agent makes to approximate the target density. The preview shows the realized density. The rule-based topology and physical sweeps also include this family by default.

**Network seed** controls random graph generation. **Puzzle seed** sets the first fracture seed and also seeds assignment, starting poses, comparison noise and scheduling tie breaks. Subsequent games use consecutive seeds. Leave it blank for the reproducible default series, or to select an archived fracture in a single 30-shard game. Repeating a configuration reproduces its initial setups. The compute deadline can still affect the number of decisions. Target density and rewiring only apply to graph families that use them.

The first trial prepares and caches its fixtures outside the checkout under `$XDG_CACHE_HOME/swarm-puzzle/fixtures-v1` (default `~/.cache/swarm-puzzle/fixtures-v1`). Later runs reuse them. The Linux trial runner requires Bubblewrap and the pinned local Ollama Mistral model. Preview and archived replays work without them. For prebuilt fixture directories, pass both paths to `./gui PUBLIC_FIXTURES PRIVATE_ASSETS`.

[Ten matched fractures and both final videos](results/v2/communicated-ring/README.md) · [Solo Mistral and scripted control](results/v2/solo-mistral/README.md) · [Two-agent diagnostic](results/v2/two-mistral/README.md)

## Iterated Mistral assembly trials

The current event-driven protocol tests ten agents on ten different Voronoi fractures, paired across two groups. Each agent chooses its own comparison, exact placement or graph-local communication. Only the strategy group carries summaries across resets. The primary score is the shared simulated time to complete **iteration 10**. A group that does not finish has no solve time. Tokens are metered without a cumulative limit.

The measured configuration for this PC uses ten concurrent 8K contexts on Ollama, a Q8 attention cache, an RTX 3080 and system RAM. The canonical launcher gives each of iterations 1–9 a 32-second decision-admission window and each final iteration 180 seconds, lets admitted actions finish, and applies a 12,000-second batch safety watchdog. Each trial has an independent admission window. Review the ten-minute compute check when auditing completed games. The final 3D recordings use the same two cameras and trajectory logs. [Results, plots and final videos](results/v2/moving-fit/) · [Architecture review and restructuring plan](docs/ARCHITECTURE_REVIEW.md)

From the checkout on this Linux host, use a new results directory and an owner-only private directory outside the checkout. The isolation launcher needs Bubblewrap, the locally installed pinned Mistral model and its read-only model store.

```sh
export PYTHONPATH=.
RESULTS=runs/llm/my-iterated-study
PRIVATE=$(mktemp -d /var/tmp/swarm-assembly-XXXXXX)
.venv/bin/python scripts/paired_trials.py "$RESULTS" "$PRIVATE" --prepare --seed-base 71000
SWARM_SUMMARY_MODE=archived-65 SWARM_REQUEST_REVISION=1 scripts/run_matched_assembly.sh "$RESULTS" "$PRIVATE"
.venv/bin/python scripts/check_paired_trials.py "$RESULTS" "$PRIVATE"
.venv/bin/python scripts/audit_assembly.py "$RESULTS" "$PRIVATE"
```

The command above reproduces the scored request and summary settings. Omit the two inline environment overrides to use the subsequent outgoing-request ledger, reminder handling and natural-ending summaries.

For controlled density experiments the paired runner also accepts `--graph-file` with an explicit `agents` count and an undirected `edges` list. The same graph is used by both groups, including any isolated nodes. Named graph families accept `--graph-seed`.

Earlier protocols remain available for historical replay. [Previous three-agent wall-clock cohort](results/v2/wall-only/) · [Earlier 12-turn cohort](results/v2/) · [Design history](docs/LOGICAL_TRIAL_DESIGN.md)

## Setup
```bash
uv sync
uv run pytest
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

The [solo player manual](agents/solo/README.md) is also the exact system message for the five-game solo study. The [five-game report, notebook and final replay](results/v2/solo-five-readme/README.md) include the raw model responses and independently verified action outcomes.

The updated [solo player manual](agents/solo/README.md) lists all five physical actions and the centimetre-based timing formula. New five-game solo runs return a cost quote for each legal proposal before Mistral approves movement. Placement quotes contain both possible charges. After execution the agent receives the measured result and actual cost in its private action history. [Five-game price and history results](results/v2/solo-five-quoted/README.md) · [Previous five-game study](results/v2/solo-five-readme/README.md)

New workbench trials use a receipt-backed notebook. The optional comparison worksheet is configured by the player's pre-game plan. The direct route keeps all legal commands available. Five fresh solo games and a connected two-agent game are documented with their histories and 3D replays. [Experiment report](results/v2/receipt-search/README.md)
