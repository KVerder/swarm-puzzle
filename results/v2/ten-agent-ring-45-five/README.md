# Five 45-piece games with private strategy memory

Ten Mistral 7B agents played on a ring with two neighbours per agent. Each fresh Voronoi fracture started with three anchors and 42 loose shards. Each agent began with four or five loose shards. Game five alone determined the score. All five decision windows closed with the vase unfinished.

| Game | Loose pieces attached / 42 | Completed inspections | Exact snaps passed / attempted | Edge-comparison requests | Puzzle clock (s) | Compute (s) |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 7 | 171 | 7/7 | 0 | 11.480 | 331.971 |
| 2 | 6 | 169 | 6/7 | 1 | 10.825 | 289.981 |
| 3 | 11 | 164 | 11/11 | 0 | 11.545 | 293.380 |
| 4 | 3 | 180 | 3/3 | 1 | 10.865 | 294.457 |
| 5 (scored) | 6 | 173 | 6/7 | 0 | 11.298 | 299.838 |

The decision window was 260 real seconds per game. Compute includes planning, decisions and reflection and totalled 1,509.627 seconds. Ollama recorded 5,760,497 tokens. The shared puzzle clock accounts for overlapping agent actions and drains admitted actions after the compute deadline. The final vase had nine pieces including its anchors. The final video runs at real speed for 678 frames at 60 fps. [Replay](final-trial.mp4) · [Progress and timing](solve-times.png) · [Per-game and cumulative tokens](scores.jsonl)

## Communication and strategy

In game two, agent 2 requested a second opinion from agent 1 on faces 23.2 and 17.0. Agent 1 saw the pending request on ten decisions and chose independent inspections each time. In game four, agent 4 asked agent 3 to find a counterpart for face 30.1. Across twelve decisions with the request visible, agent 3 chose eleven inspections and one snap. Both recipients' actual worksheet schemas exposed acceptance. A subsequent review replayed those 22 decision points and found the requester busy on every one. The planner would have rejected acceptance on all 22. [Harness review](../../../docs/HARNESS_REVIEW_V2.md) · [Opportunity audit](opportunity-audit.json) There were zero accepted requests, free-text messages, relays and piece transfers. No agent reached a decision with an empty bench.

Within each game every completed inspection tested a distinct physical face pair. Of 33 successful snaps, 12 attached to a shard another agent had placed earlier. Shared vase visibility allowed this progress across the ring without messaging. Across all 50 agent-games, both starting and ending worksheet settings were effectively identical: nearest public dimensions, vase first, threshold 0.8. The planning prompt suggests those settings. Receipts verify memory continuity but the notebook schema primarily records physical search settings and past actions. This series used a single topology and had no silent control. [Behaviour counts and settings](behaviour.json)

## Incorrect snaps and verification

Two of 35 exact snaps were rejected. In game two, 10% inspection noise raised a non-sibling reading from 0.7403 to 0.8035. In game five, a different non-sibling pair already had a high clean similarity of 0.9811 and read 0.9652 with noise. Both failed pieces returned to their benches. Each agent explored further without retrying the rejected pair. Neither shard subsequently attached. Private solution data was checked separately from model prompts. The inference process could see the model store and could access neither the workspace nor the private answer file. [Isolation check](isolation.json)

Independent replay reproduced all five event streams. The archive includes prompts and replies, receipts, the five pre-game plans and post-game reflections for each player, verified notebooks, configurations and public observations. The 23-piece game used a longer 360-second decision window. Comparisons of placement counts across the two experiments also reflect that difference. [Trial archive](trial-logs.tar.gz) · [Fractures and seeds](fractures.jsonl) · [Model identity](model.json)
