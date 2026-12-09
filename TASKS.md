# Open tasks

Status: `[ ]` open · `[~]` in progress · `[x]` done

## Build (this session)
- [x] [A] Asset pipeline: load, normalise, Voronoi fracture, true poses, adjacency, anchors
- [x] [B] World engine: state, ticks, fit_score (noisy, per-agent), snap, remove, give, joint compare
- [x] [F] Scoring: adjacency %, pose error, silhouette IoU / SSIM
- [x] [G] Logging: append-only JSONL event log + replay
- [x] Tests: oracle = 100 %, random ≈ 0, no truth leakage, scope rules, tick accounting (54 tests)
- [x] Stress sweep of the asset pipeline (72 builds n≤300 + 6 at n=1000, all clean)
- [ ] Rerun stress with the new alignment-correctness invariant (n up to 1000)
- [x] Performance at n = 1000 shards / 100 agents (oracle: 42 ticks, 16.6 s)
- [x] Calibrate noise σ (30 and 100 shards, greedy, no comms; see WORKLOG). 100 shards with σ 0.1–0.2 leaves room below ceiling
- [ ] Decide noise σ and tick limit for the first topology sweep (needs comms layer)

- [x] Process metrics from logs: accuracy over time, t50/t90, removals, gives (`swarm/analysis.py`)

- [ ] Persistent fit cache per puzzle, shared across runs (true scores and poses are fixed per puzzle; noise is added per agent on top). Would speed up rule-based sweeps a lot

## Later (not this session)
- [ ] [C] Comms layer: inbox, token budget, per-message cap
- [ ] [D] LLM agent harness, prompts, tool schemas
- [ ] [H] Viewer (replay a run log in 3D)
- [ ] Rough (non-planar) fracture surfaces (v2): planar Voronoi cuts are cleaner than real breaks
- [ ] Per-pixel textured rendering (current renderer uses per-triangle colour)
- [ ] Gravity / support: removing a shard leaves attached shards floating

## Design decisions still open
- [ ] Sub-assemblies: may two matching *unplaced* shards be glued off the vase? (now: no; joint compare is information only; see WORKLOG)
- [ ] Should held (unplaced) shards of other agents be visible to everyone? `World.held(a)` is public to code; decide what the LLM observation shows
- [ ] Shard counts per difficulty (proposal: 30 / 100 / 1000)
- [ ] Synchronous vs async rounds (built synchronous)
- [ ] Token budget size and per-message cap
- [ ] Cap on shards held per agent (only if hoarding shows up)
