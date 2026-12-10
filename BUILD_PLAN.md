# Swarm vase reassembly — build plan

Status (2026-12-10): **P0 and P1 built and tested** (`swarm/`, 84 tests). [A] asset pipeline, [B] world engine, [F] scoring, [G] logs + replay, and the oracle/random/greedy baselines exist. Not built: [C] comms layer, [D] LLM harness, [E] inference, [H] viewer. What was built, measured and fixed is in `WORKLOG.md`; open work is in `TASKS.md`.
Perception is through **tools** (decided 2026-12-09): the engine does geometry, the LLM does strategy and coordination.

## 1. Research question
**(b) Does sparse vs dense communication topology trade early speed for final quality, and does the winner flip as the puzzle gets more ambiguous?**
Sniff test against Lazer & Friedman 2007 / Mason & Watts 2012: dense should win on easy puzzles and in the short run; sparse should catch up or win on hard (ambiguous) puzzles.

Independent variables: topology (ring, small-world, scale-free, random, complete), density (mean degree k), n agents {1, 10, 100, 1000}, difficulty (shard count, shard heterogeneity, texture on/off).
Fixed: model, token budget, time limit, the 3 anchor shards, prompts.
Dependent variables: accuracy, time to solve, tokens spent, efficiency frontier.

## 2. System overview

```
 vase.glb ──► [A] Asset pipeline ──► shards + true poses + adjacency + anchors
                                             │
                     ┌───────────────────────┴───────────────┐
                     ▼                                       ▼
              [B] World engine  ◄── actions ──  [D] Agent harness ◄──► [E] Inference backend
              (state, physics, snap, fit)        (rounds, prompts,          (vLLM / API)
                     │                            tool calls, memory)
                     │                                  ▲
                     │                          [C] Comms layer
                     │                          (graph, inbox, token budget)
                     ▼
              [F] Scoring ──► [G] Runner + logs ──► [H] Viewer + analysis
```

## 3. Components

### [A] Asset pipeline (offline, run once per difficulty setting)
- Load the GLB (trimesh), normalise scale, centre.
- ~~Make it fracturable in Blender~~ Not needed: the Poly Haven vase is a closed solid with a 9–15 mm wall once UV-seam vertices are merged (WORKLOG 2026-12-09).
- **Fracture** (built): Voronoi cells via `manifold3d` plane trims; seeds on the wall mid-surface (through-wall, sherd-like cuts). Seed count → shard count; clustered fraction `h` → heterogeneity (cluster width scales with seed spacing, so `h` doesn't change the shard count). Fracture faces are planar (limitation: real breaks are rough; v2).
- Mark the **3 anchor shards** (base, belly, rim). Same shards and positions across all runs at a given difficulty.
- Outputs per shard: mesh, texture, true pose, list of fracture faces, ground-truth adjacency (which shards share a fracture face). Ground truth is stored apart from what agents can access.
- Sanity test: placing every shard at its true pose renders identically to the original.

### [B] World engine
- State: per shard pose, owner, placed or held. (Built.)
- **Physics/time** (built, simplified): synchronous ticks; every action has a fixed tick cost (fit 2, joint fit 2, snap 3, remove 2, give 1). **Deviation:** no movement time or table positions; snap includes moving. No gravity: removing a shard leaves shards attached to it in place.
- **Physical time (built 2026-12-10, optional):** `swarm/physics.py` replaces the fixed costs with motion durations on a PyBullet table (stations, one hand per agent, min-jerk carries, settling under gravity); 1 tick = 0.1 s; timed runs (60 s) and MP4 renders via `swarm/physrun.py`. Placed shards are static (no gravity on the vase yet).
- **fit_score(shard_a, face_i, shard_b, face_j)**: (1 call at a time per agent, costs ticks; shard_a held by caller, shard_b held by caller, placed, or held by a graph neighbour → joint compare, both agents busy) geometric fit of two fracture faces (align boundary curves, ICP residual + texture continuity along the seam). Computed from geometry only, never from the truth labels, otherwise the experiment leaks.
- **snap(shard, face, target_shard, target_face)**: engine solves the exact 6-DoF pose; the LLM never writes coordinates. Rejects collisions.
- Fit scores are computed lazily and cached per run (~4 ms per rejected pair, ~12–26 ms per true pair). Faces whose areas differ by more than 2× score 0 without alignment.
- Noise knob (built): per-agent deterministic Gaussian noise on fit scores. Chipped edges and missing shards: v2.
- **Added 2026-12-10:** joint compare may also target a *placed* shard (a neighbour gives a second opinion on the requester's held shard), so independent readings of one held × placed pair can be pooled. Perceived face sizes (`describe_shard`) carry per-agent log-normal noise (`size_noise`, default 0.15): exact sizes identified every true partner (WORKLOG).

### [C] Communication layer
- Static networkx graph over agents.
- `send(to, text)` delivers to graph neighbours only, next round. `broadcast` = all neighbours.
- **Shared token budget** counted with the model's tokenizer; per-message cap (e.g. 150 tokens). Budget covers messages; separately log total inference tokens (prompt + output) as the true cost.
- Everyone sees the shared physical scene (placed shards), so topology only governs talk.

### [D] Agent harness (yes, build our own; see §5)
Per round, per agent:
1. Build observation: own shards, local scene summary (placed shards near my shards, open fracture faces on the assembly), inbox, short scratchpad memory, budget left, time left.
2. Call model with tool schemas.
3. Validate and execute tool calls (only on owned shards), charge ticks/tokens.
4. Append bounded memory (agent writes its own ≤100-token note).
Tools: `my_shards()`, `open_faces(region?)`, `fit_score(...)`, `snap(...)`, `remove(...)`, `give(shard, neighbour)`, `send(...)`, `note(...)`, `pass()`.
`give` and joint `fit_score` only along graph edges (decided 2026-12-09): topology governs physical exchange as well as information. Ownership transfers with the shard; equal split holds only at t=0. Log every give for analysis (shard flow vs message flow).
Max K tool calls per round per agent so no agent monopolises time.

### [E] Inference backend
- Dev: hosted API with a small model (cheap, no infra), small n.
- Scale: **vLLM** on one Azure GPU VM (A100/H100), OpenAI-compatible endpoint, continuous batching. All n agents of a round go out as one concurrent batch → round latency ≈ slowest agent.
- Fixed seed + temperature per run; log model name + version.

### [F] Scoring
- **Primary: correct adjacency %**, i.e. the fraction of true neighbour pairs placed in the correct relative pose. Exact, cheap.
- Pose error per shard after aligning on the 3 anchors (mm / degrees).
- **Visual: 5 fixed views** of the original vs reconstruction; silhouette IoU + SSIM (built, numpy rasteriser). Measured: weak near the floor (random placement still gets IoU ≈ 0.5), so adjacency stays primary.
- Process: time to 50/90% accuracy, tokens spent, removals (mistake corrections), messages per edge, how far information travels.

### [G] Runner + logging
- Config file per run (YAML): asset version, difficulty, topology, k, n, model, budget, seed.
- JSONL event log: every observation, tool call, message, token count. Replayable.
- Results table (parquet) for analysis. Sweep runner with resume.

### [H] Viewer + analysis
- three.js replay: vase assembling over time, shards coloured by owner, toggle original overlay.
- Network panel: agents as nodes, message flow animated on edges.
- Notebook: accuracy-vs-time curves per topology; efficiency frontier (accuracy vs tokens); the easy/hard crossover plot.

## 4. Models
**Start with one model.** Topology is the variable; mixing models adds a second variable and correlated-vs-diverse error effects you can't separate yet.

Criteria: reliable tool calling at small size, cheap, open weights (runs on vLLM), long-ish context (8–32k).
Candidates (verify current versions at build time): Qwen3-4B / Qwen2.5-7B-Instruct (strong tool calling), Llama-3.2-3B-Instruct, Phi-4-mini, Gemma-3-4B.
Plan: shortlist two, run a 20-minute tool-calling reliability test on the harness (malformed-call rate, valid-snap rate), pick the winner.
Phase 2 option: mixed-family swarms (diversity study; ties to Kim et al. 2025 correlated errors).
Dev prototyping: a cheap hosted model so harness bugs aren't confused with model weakness.

## 5. Why our own harness, not AutoGen / CrewAI / LangGraph
- Need **synchronous rounds** across up to 1000 agents; frameworks are built for a handful of conversational agents.
- Need **exact token accounting** and a shared budget enforced centrally.
- Need **network-restricted messaging** and full replay logs.
- Need determinism and speed. The harness is ~300–500 lines: a loop, a prompt builder, a tool dispatcher, a batch call.

## 6. Baselines and controls
- **Oracle**: places all shards from truth → must score 100% (tests scoring).
- **Random agent**: random snaps → floor.
- **Rule-based agent**: greedy best-fit_score with a threshold, gossip via the same comms layer. Cheap ABM to run the whole sweep first and predict what LLMs should show.
- **n = 1**: one agent owns everything, no comms = lone solver.
- **No-comms swarm**: n agents, empty graph → isolates the value of communication.

## 7. Build phases (each ends with a check)
| Phase | Build | Done when |
|---|---|---|
| P0 | Asset pipeline | Vase fractured at 3 difficulties; true-pose render matches original |
| P1 | World engine + fit_score + scoring | Oracle = 100%, random ≈ 0; true pairs rank top in fit_score most of the time |
| P2 | Comms layer + rule-based agents + runner | Full topology sweep runs; sparse/dense curves look Lazer & Friedman-like (or we understand why not) |
| P3 | LLM harness, hosted small model, n=10 | Agents complete runs with <5% malformed calls; replay viewer works |
| P4 | vLLM on Azure, model pick, scale to 100 then 1000 | Cost/run and time/run measured |
| P5 | Pre-registered experiment grid | Results + stats (seeds ≥5/cell, correction for multiple comparisons) |
| P6 | Extensions | Mixed models, roles/specialisation, noise/missing shards |

## 8. Cost sketch (rough, verify in P4)
Per agent per round ≈ 1.5k prompt + 200 output tokens. 40 rounds × 1000 agents ≈ 60M prompt + 8M output tokens per run. Small model on one H100 with vLLM: order of tens of minutes to ~1 hour per run. Grid of ~5 topologies × 3 densities × 3 difficulties × 5 seeds = 225 runs at n=1000 is expensive. Plan to run the full grid at n ≤ 100 and only a slice at n = 1000.

## 9. Risks
- ~~Fracturing a non-watertight thin shell~~ resolved: the asset is a closed solid.
- fit_score too good → puzzle trivial, topology irrelevant. Too bad → nobody solves anything. Must tune so that ambiguity is real.
- Leakage of truth through tools or shard IDs (shuffle IDs, no ordering hints).
- Small models fail at tool calling → prompts/format matter as much as topology. Hold prompts fixed across conditions.
- Observation size at n=1000 (agents must see a local summary, not the whole scene).
- ~~Asset licence~~ resolved: Poly Haven, CC0 (verified).

## 10. Open decisions
1. ~~Confirm tools-based perception~~ DECIDED 2026-12-09: tools. Constraints so it doesn't null the topology effect: (a) per-agent noisy fit_score (independent seeds) so agents hold differing beliefs; (b) physical realism: fit_score = physically holding two edges together, so one comparison at a time per agent, each costing ticks; scope = a shard the agent holds × a shard it holds or one already placed or a shard held by a graph neighbour via joint compare (both agents spend the ticks; non-neighbours' unplaced shards only via comms or give chains); (c) tool-call output tokens counted in the budget metrics; (d) tune noise so lone solver (n=1) and no-comms swarm don't reach ceiling.
2. Shard counts per difficulty (e.g. 30 / 100 / 1000?).
3. Round structure: fully synchronous rounds (recommended) vs async.
4. Budget size and per-message cap.
5. ~~Anchors~~ built: nearest shards to 2 % / 45 % / 97 % of height at 0°/120°/240° azimuth. Excluded from placement scores; anchor–anchor pairs excluded from adjacency accuracy.
6. Hosted dev model and Azure GPU choice.
