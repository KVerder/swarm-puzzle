# Open tasks

Status: `[ ]` open · `[~]` in progress · `[x]` done

## Build (this session)
- [~] [A] Asset pipeline: load, normalise, Voronoi fracture, true poses, adjacency, anchors
- [ ] [B] World engine: state, ticks, fit_score (noisy, per-agent), snap, remove, give, joint compare
- [ ] [F] Scoring: adjacency %, pose error, silhouette IoU / SSIM
- [ ] [G] Logging: append-only JSONL event log + replay
- [ ] Tests: oracle = 100 %, random ≈ 0, no truth leakage, scope rules, tick accounting

## Design decisions still open
- [ ] Shard counts per difficulty (proposal: 30 / 100 / 1000)
- [ ] Synchronous vs async rounds (built synchronous)
- [ ] Token budget size and per-message cap
- [ ] Cap on shards held per agent (only if hoarding shows up)
