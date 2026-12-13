# Five solo Mistral games with a player manual

All five games ended with zero of 27 loose pieces attached. The scored fifth game had no solve time.

One isolated Ollama Mistral agent played five consecutive games on freshly generated 30-shard Voronoi fractures, seeds 81001–81005. Three anchors were already attached in each. The other 27 pieces all began on the agent's bench. Each real model call chose a verb and its own operands. Each game started with a new world, cleared private note and empty measurement history. The full cumulative notebook from earlier games went into the next planning call; its resulting plan went into the in-game decisions.

The exact player README went into planning and reflection and was the system message for every decision. A short command cue followed the observation. The player had 285 real seconds to start decisions per game, with no limit on simulated time. All five games used the same model, grammar, manual, noise and decision window. The fifth game was scored. A solo, single-sequence diagnostic cannot separate the effects of notebook learning from differences in fracture difficulty. [Instructions the player received](agent-README.md) · [Model identity](model.json) · [Fresh fracture digests](fractures.jsonl) · [Service isolation](isolation.json)

## Behaviour and learning

| Game | Decisions | Physical comparisons | Distinct pairs compared | Snap attempts | Wrong snaps | Correct pieces | Simulated activity (s) | Total tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 208 | 206 | 1 | 2 | 2 | 0/27 | 80.636 | 1,180,578 |
| 2 | 211 | 209 | 1 | 2 | 2 | 0/27 | 80.532 | 1,243,163 |
| 3 | 217 | 214 | 1 | 3 | 3 | 0/27 | 85.086 | 1,252,127 |
| 4 | 202 | 200 | 2 | 2 | 2 | 0/27 | 78.254 | 1,213,659 |
| 5 | 212 | 199 | 1 | 13 | 13 | 0/27 | 110.213 | 1,252,367 |

The complete run took 1595.4 real seconds from launch through the final render, and used 6,141,894 model tokens. In 1022 of 1028 comparison choices the private evidence ledger already held a reading for the selected pair. There were 22 wrong placements out of 22 attempts, including 17 retries after the agent had already received an exact failure for the same pair. The motion audit verified 22 returns to the starting pose.

In games 1–3 the agent tested one pair per game. On the last 50 decisions in each, the clock was the only changing field in the observation. Measurements for the same agent and pair remain stable. A visual comparison returns the shard to its starting pose, so it exposes no new face. Twenty identical recent events and one distinct ledger entry can present the model with virtually the same decision repeatedly. Game 2 included private notes about the selected pair. Game 3 reused the game-2 plan word for word after normalizing whitespace and case. Game 4 inspected two pairs with readings 0.0161 and 0.0357. It spent 145 comparisons on the former and 55 on the latter.

The previous notebook reached each new planning request, and its generated plan reached each decision. The reflection prompt listed per-action counts and outcomes but omitted the operands from its event records. This prevented the reflector from directly distinguishing hundreds of repeats from many equally low-scoring pairs. Game 2 identified a failed pair from its last private note. Game 3 claimed it continued searching and adjusting even though the log contains one tested pair. Explicitly exposing repeated-pair counts and tracking whether the next game actually changes search behaviour would test this explanation.

In game five the planner received 16,788 characters of prior notebook. All 199 inspections and 13 placement attempts selected `0.2` and `2.2`. The agent saw its 0.0 reading before each snap. Its eleven in-game notes named that same pair. The private verifier counted fifteen correct placements available at reset. The agent’s reflection described adjustments and an intention to search more efficiently. Its decisions show no sustained increase in exploration across the series. There were no model errors or command rejections, no recorded context truncations, and the independent replay reproduced every trial.

[Fifth-game 3D replay](final-trial.mp4) · [Solve-time plot](solve-times.png) · [Original strategy notebook](vase-repair-skill.md) · [Independent behavioural and physical audit](behaviour.json) · [Every decision prompt, raw reply and event](model-records.tar.gz) · [Context audit](context.json)
