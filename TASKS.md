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
- [~] Calibrate noise σ so n=1 and no-comms swarm stay below ceiling (30 shards done; 100 next)

## Later (not this session)
- [ ] [C] Comms layer: inbox, token budget, per-message cap
- [ ] [D] LLM agent harness, prompts, tool schemas
- [ ] [H] Viewer (replay a run log in 3D)
- [ ] Rough (non-planar) fracture surfaces (v2): planar Voronoi cuts are cleaner than real breaks
- [ ] Per-pixel textured rendering (current renderer uses per-triangle colour)
- [ ] Gravity / support: removing a shard leaves attached shards floating

## Design decisions still open
- [ ] Shard counts per difficulty (proposal: 30 / 100 / 1000)
- [ ] Synchronous vs async rounds (built synchronous)
- [ ] Token budget size and per-message cap
- [ ] Cap on shards held per agent (only if hoarding shows up)
