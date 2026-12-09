# Swarm puzzle

LLM agent swarms on static communication networks reassemble a broken 3D vase. The experiment measures how network topology (ring, small-world, scale-free, random, complete) affects the speed, token cost and quality of collective problem-solving.

![exploded 30-shard puzzle](docs/exploded_30.png)

**Status:** the physical world is built and tested: fracture pipeline, world engine, scoring, logs with exact replay, and rule-based baselines. The communication layer and the LLM agent harness come next.
- `BUILD_PLAN.md`: design
- `WORKLOG.md`: everything built, measured and fixed, with numbers
- `TASKS.md`: open work

Asset: [Antique Ceramic Vase 01](https://polyhaven.com/a/antique_ceramic_vase_01) by James Ray Cock, Poly Haven, CC0.

## Setup
```bash
uv sync
uv run pytest            # 84 tests, ~2 min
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
| `swarm/engine.py` | synchronous ticks; `fit`, `request/accept/decline_compare`, `give`, `snap`, `remove`, `wait`; scope and neighbour rules; per-agent deterministic noise; collision check |
| `swarm/scoring.py` | adjacency accuracy (primary), correct/wrong placements, silhouette IoU, SSIM |
| `swarm/runlog.py` | JSONL logs (header with config, graph, ownership, code version; every action and result; per-tick state digests) and exact replay |
| `swarm/baselines.py` | oracle (100 %), random (floor), greedy rule-based agent, runner |

Agent rules: each agent holds shards and acts only on its own. Comparing two edges is a physical act: one comparison at a time, and it costs ticks. An agent can compare a held shard against another held shard or a placed one, or with a graph neighbour's held shard through a joint compare. Shards can be given to graph neighbours. `snap` solves the exact pose from geometry and rejects collisions.

![30 shards, 10 silent greedy agents, noise 0.3](docs/example_run_noise0.3.png)
*30 shards, 10 greedy agents with no communication, noise σ = 0.3: 14 correct, 12 wrong (red), anchors green.*
