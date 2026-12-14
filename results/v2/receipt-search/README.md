# Verifiable Mistral vase assembly

The experiment asks whether the same local language model can assemble a fractured vase through noisy pair comparisons and exact placement tests, and whether its diary accurately describes the actions that ran. The previous ten-shard series attached zero loose pieces in five games and repeated a known failed snap 111 times. [Previous study](../solo-ten-combined/README.md)

## What changed

The environment still moves a selected shard to compare it, returns it to the bench, and separately charges the placement motion if the actor chooses an exact test. Three shards start attached. Each of the seven remaining shards must reach the vase. A comparison gives a stable per-agent reading with up to 0.10 additive noise. The private sibling verifier decides the exact outcome for the tested pair.

Mistral chooses its search order, preferred location and evidence threshold at planning time. In worksheet mode the harness lists up to ten unmeasured pairs using visible dimensions, or the exact tests for pairs that satisfy the actor's threshold. In direct mode Mistral can choose every legal action and operand, including an unmeasured snap, a repeat, a bench join or communication. Every physical action in both modes requires an explicit model selection. This assistance changes the experiment. The results apply to the model using this interface.

Each private notebook now separates prospective plans from historical evidence. The model can cite its own completed event IDs. The controller generates the corresponding facts and team result from the ledger. A predicted attachment, cancelled command, or undelivered request earns no placement credit. The solo runner reconstructs the cumulative Markdown before loading it on the next fracture. Raw model responses, prompts and action journals are archived separately. Persistent planning currently supports three structured search settings and citations. Spoken strategy between connected agents remains open-ended.

## Development on one fracture

| Interface on seed 116001 | Actual behavior | Attached |
|---|---|---:|
| Worksheet shown alongside ordinary commands | 16 comparisons, 21 failed bench joins, one failed snap | 0/7 |
| Physical intentions and ordinary actions used different initial JSON keys | 48 checks of existing seams | 0/7 |
| Both routes start with the same JSON key | 14 comparisons followed by seven successful exact snaps in 21 decisions | 7/7 |

The first two pilots had 100-second decision windows. The third had a 360-second window and finished in 49.23 real decision seconds. An honest diary alone did not fix the behavior. These pilots changed multiple parts of the interface and establish feasibility. [First pilot](worksheet-pilot/diagnostic-audit.json) · [Second pilot](intent-pilot/diagnostic-audit.json) · [Solved pilot](solo-pilot/diagnostic-audit.json)

The first connected pair used a different fracture, seed 116002. They attached four and three shards respectively, completing the vase in 16.525 simulated seconds. Once one agent had emptied its bench, it repeatedly proposed collaboration while its partner moved the last piece. There were 41 collaboration proposals including reminders. One reflection prompt was truncated and a notebook response failed validation. Gameplay and individual completions were independently replayed. End-to-end token totals for this interrupted pilot are unavailable. [Gameplay audit](interrupted-duo/gameplay-audit.json) · [Original gameplay records](interrupted-duo/gameplay-log.tar.gz)

## Replication protocol

Five newly generated fractures were reserved for the solo series after interface development. Each game started with empty inventory history and received only the same player's verified notebook from earlier games. Each game allowed 360 real seconds to start decisions. The simulated clock advances only for world actions. Game five was the scored game. A fresh connected pair then received the same fifth fracture with separate, initially empty notebooks and split ownership. The model was the locally pinned Mistral 7.2B Q4_K_M build. [Model digest](five-solo/model.json) · [Fractures](five-solo/fractures.jsonl) · [Model namespace check](five-solo/isolation.json)

## Five held-out solo games

| Game | Fracture seed | Attached | Simulated solve seconds | Real compute seconds | Inspections | Wrong / all snaps | Known-failure retries | Metered tokens |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 117001 | 7/7 | 45.32 | 172.70 | 42 | 1/8 | 0 | 505,989 |
| 2 | 117002 | 7/7 | 31.48 | 78.09 | 21 | 1/8 | 0 | 227,476 |
| 3 | 117003 | 7/7 | 54.26 | 157.78 | 35 | 6/13 | 4 | 474,312 |
| 4 | 117004 | 7/7 | 55.35 | 157.44 | 37 | 6/13 | 0 | 493,831 |
| 5 | 117015 | 7/7 | 60.79 | 188.25 | 40 | 7/14 | 2 | 561,867 |

Mistral solved all five in 754.27 real compute seconds total, including planning and reflection. It selected nearest public dimensions, vase first and a threshold of 0.8 in every plan. It made 175 paid inspections across 171 distinct within-fracture pairs. The final game was slower than the first. A matched control would be needed to estimate the contribution of memory.

All 21 failed placements returned their pieces. Each affected piece was subsequently placed correctly. Six snaps repeated a previously rejected pair. The other 15 were first failed attempts at those pairs within each fracture. No incorrect pair was attached. Noise changed 170 of 175 readings at four decimal places, with zero crossings of 0.8. None of the failed attempts followed a visible reading of 0.8 or higher for the selected pair. All physical comparisons against vase faces cost less than a snap of the same pair from the same starting pose.

The predicted attachment count was accurate on only 60 of 231 turns. The notebook records the actual completed result even when the player's forecast is wrong. [Per-turn audit](five-solo/behaviour.json) · [Noise and cost checks](five-solo/evidence-summary.json) · [Notebook](five-solo/vase-repair-skill.md) · [Delivered manual](five-solo/agent-README.md) · [Raw model records](five-solo/model-records.tar.gz) · [Solve-time plot](five-solo/solve-times.png) · [Final 3D replay](five-solo/final-trial.mp4)

## Replaying the known failures

In game three the agent chose the same previously failed pair four times. At those four exact observations we repeated inference on the original interface and with the actor's own negative event ID printed on the selected target before approval. The modified interface accepted all the same physical pairs. No probe acts on the puzzle. Condition order alternated between observations.

One of four baseline reruns approved a known failure. Zero of four with the receipt printed on the target did. On decision 2.0.15 the baseline reproduced the failed 9.3 to 4.0 snap. With the receipt present it inspected the fresh pair 9.2 and 8.0. Three original decisions did not reproduce under the baseline, so this probe establishes an example of changed behavior and leaves the size of any effect uncertain. The marker remains available for further testing. [All eight decisions](retry-probe/decisions.json) · [Exact prompts and replies](retry-probe/packets.jsonl.gz)

## Two agents on the scored solo fracture

Both agents started with empty private notebooks in each attempt. Four loose shards belonged to one and three to the other. They shared the vase and could communicate over one edge. The real admission window was 360 seconds in every attempt.

| Communication interface | Attached | Simulated solve seconds | Real compute seconds | Decisions | Proposals | Reminders | Local follows | Metered tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Immediate next turn | 6/7 | Unsolved | 373.28 | 138 | 1 | 106 | 0 | 1,400,523 |
| Choice of notification on request delivery | 7/7 | 15.28 | 224.27 | 96 | 1 | 65 | 0 | 832,950 |
| Explicit follow on an existing request | 7/7 | 18.63 | 56.49 | 40 | 1 | 0 | 3 | 230,705 |

The empty-handed agent chose an immediate next turn on every send in the middle run. In the last run it selected the local follow action three times for the same pending request. Two placements woke it for a new decision. The third subscription lasted to completion. The original proposal remained pending. Local registration costs 0.05 simulated seconds, sends nothing to the neighbour, and leaves all direct actions available at the decision. The agent choosing to follow controls its own decision schedule.

The final pair made 29 comparisons and seven snaps. Agent 0 attached four pieces and agent 1 attached three. There were no incorrect snaps, jointly requested comparisons, transfers or relays. With one network edge a multi-hop relay is impossible. The reduced polling saved real inference time. The scored simulated solve was slightly slower than the preceding successful attempt. The model chose different physical actions across these runs. [Immediate-turn audit](two-immediate/diagnostic-audit.json) · [Notification-choice audit](two-agent/diagnostic-audit.json) · [Final physical and decision audit](two-follow/diagnostic-audit.json) · [Two-agent replay](two-follow/final-trial.mp4) · [All two-agent model records](two-follow/trial-log.tar.gz) · [Agent 0 notebook](two-follow/agent-00-vase-repair-skill.md) · [Agent 1 notebook](two-follow/agent-01-vase-repair-skill.md)

On the previously unused fracture seed 116003, a fresh pair using the final interface also attached all seven loose pieces. It took 18.99 simulated seconds, 54.51 real compute seconds and 218,124 tokens. The actors made 26 inspections, seven correct snaps, one collaboration proposal and three local follows, with zero reminders. This run was reserved for replication and was not rendered. [Independent replay and audit](two-heldout/diagnostic-audit.json) · [Raw records](two-heldout/trial-log.tar.gz)

## Remaining experimental questions

- Separate memory effects from fracture difficulty using a matched no-memory cohort with the same harness, budgets and seeds. These solo runs kept identical search settings and did not show a consistent improvement in time.
- Separate physical concurrency and incidental help from communication that changes a decision. These two agents could complete the vase using their own pieces and the visible assembly. Larger matched cohorts across different graph densities are needed for a network effect.
- Measure whether presenting the exact failure at approval reduces retries in whole games. Direct mode intentionally permits a previously failed pair. Unrealistic attachment predictions remain measurable even when the historical notebook is correct.
- Broaden prospective notebook strategies for collaborative experiments. Current persistent settings capture search order, location and threshold. Multi-step division of labour and forwarding policies need a representation that can carry strategic ideas while keeping historical claims verifiable.
