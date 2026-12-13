# Full-action Mistral pilot

Twenty runs paired ten new 30-shard Voronoi fractures across strategy and no-memory conditions. Three agents on a ring each had twelve turns. Every trial stopped at its decision budget with zero loose shards placed. Solve times and a wrong-snap rate cannot be estimated from this cohort. Both conditions generated a strategy before and after every trial, giving 120 agent-written summaries. Each new control planning call started with empty memory.

| Measure | Strategy | No memory |
| --- | ---: | ---: |
| Solved trials | 0 | 0 |
| Decisions | 360 | 360 |
| Completed individual fits | 171 | 140 |
| Distinct agent/pair readings within trials | 28 | 28 |
| Fits that tested true siblings | 1 | 0 |
| Readings crossing the diagnostic 0.8 boundary | 0 | 0 |
| Delivered comparison requests | 143 | 143 |
| Requests seen on a recipient turn | 130 | 117 |
| Accepted comparisons | 0 | 0 |
| Directed or broadcast text messages | 1 | 5 |
| Transfers | 0 | 0 |
| Completed snaps | 0 | 0 |
| Incorrect snaps | 0 | 0 |
| Rejected physical or communication decisions | 46 | 77 |
| Median simulated seconds at stop | 2.1 | 2.05 |

The entire paired batch, including planning, reflections and the two final renders, took 12.47 minutes. Only action and delivery costs advance the shared simulated clock. The plots mark censored trials at their stopping time. Each trial-10 video spans 30 seconds at 60 fps. It shows the recorded table state and traffic in the original two-camera scene.

[Strategy replay](strategy-trial-10.mp4) · [Control replay](no-memory-trial-10.mp4) · [Strategy timing plot](strategy-times.png) · [Control timing plot](no-memory-times.png) · [Scores](scores.csv)

## Why the earlier results looked fast

The earlier timing pilot preselected specific candidate pairs, ranked by exact geometry. Selecting the first snap on every turn reproduced all ten recorded scores and elapsed times, with 27 correct pieces in exactly 27 decisions per trial and no model calls. The final action sequence took 23.856 simulated seconds in the logical runner. Its matched PyBullet replay took 22.9 seconds and also placed all 27 pieces. This comparison isolates execution of an already determined successful sequence. The three historical Qwen trials had ten agents, different placement and removal rules, agent-addressed actions and a 600-second cap. Their scores cannot establish a Mistral–Qwen performance difference.

[Ranked scores](diagnostics/ranked-mistral-scores.jsonl) · [First-snap ablation](diagnostics/first-snap-ablation.json) · [Matched physical replay](diagnostics/matched-physical.json) · [Historical Qwen scores](diagnostics/qwen-physical-scores.jsonl)

## Search and communication

On the opening turn of fracture 1, agent 0 could name 576 different legal snaps and 2,620 fits. Across the ten initial worlds there were 24,406 legal held-to-vase options and 160 true matches. The post-run auditor calculated those figures with the private fixtures. Agents received ID-ordered inventories only.

On strategy trial 9 an agent measured a true held-to-vase pair at 0.955. It then requested a second opinion. None of that condition's 143 requests was accepted, although 130 appeared in a recipient's observation. Retaining strategies produced no improvement in placements. The per-agent reflection is self-report. The raw event stream establishes which actions actually happened.

## Verification

Every recorded model decision was replayed without inference. The replay checks observe the matched starting ownership, world reset, summary carryover, motion limits, actor-authored operands, consent, recipients, requests and final state. The implementation permits a comparison reading to shift by up to 0.10. The same agent repeats its reading for the same pair within a trial. Another agent measures independently. A scripted threshold-policy test changes its choice between wait and snap under the measured noise in the historical independent-interface fixture. The full-action cohort omits wait entirely. Separate controlled fixtures exercise incorrect snap recovery, exact group placement, transfer consent and the other actions.

The post-trial noise probe used the first eligible agent-initiated measurement in each arm and fracture. It repeated the agent's following decision with the original observation and then with the noisy value replaced everywhere by the clean value. It could test 20 decisions, reproduced 16 original choices of action and face operands and found a different choice in 1 of those reproductions. This metric compares the action name and face operands. Message wording and choice of helper are separate outcomes. In the one changed case, Mistral requested help at a reported 0.0000 and chose another fit at the clean 0.0417. Five further interleaved repeats per condition all requested help. The initial difference did not replicate. This pilot establishes that the reading is perturbed, but does not establish a reproducible effect on Mistral’s decisions.

[Full prompts, replies, strategy summaries, observations and event logs](trial-logs.tar.gz) · [Replay audit](replay-audit.json) · [Aggregate counts](summary.json) · [Model identity](model.json) · [Fracture seeds and digests](fractures.jsonl)

The asset generator can regenerate private fixtures from the tracked vase and fracture seed base 71000. The archive excludes sibling maps and true asset files. Instructions are in the repository README. Complete equivalence between logical and rigid-body dynamics has only been spot-checked for the single successful historical sequence. Physical parity for transfers, bench operations and failure trajectories remains open.
