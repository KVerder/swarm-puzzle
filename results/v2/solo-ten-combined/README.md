# Five solo games with ten shards and one reply per action

All five games finished with zero of seven loose shards attached. Mistral made 408 inspections, 118 unsuccessful snap attempts and zero bench joins. Of the 118 snaps, 111 repeated an exact failure already present in the actual model prompt. The other seven were first attempts at a face pair within that fracture. The negative verifier result returned the shard to the bench every time.

| Game | Inspections | Exact snaps | Distinct snap pairs | Known-failure retries | Simulated seconds |
|---|---:|---:|---:|---:|---:|
| 1 | 79 | 26 | 1 | 25 | 96.316 |
| 2 | 80 | 24 | 2 | 22 | 101.434 |
| 3 | 92 | 13 | 2 | 11 | 75.992 |
| 4 | 69 | 36 | 1 | 35 | 142.864 |
| 5 | 88 | 19 | 1 | 18 | 86.645 |

In game one the first 25 snaps all tested held face `1.0` against vase face `0.0`, after an inspection reading of 0.0821. Turn 12 gave an exact negative. Turn 13 retried with the failed pair already listed in the delivered prompt. The 25th attempt came on turn 72. Those 24 retries alone cost 62.298 simulated seconds. Mistral tried the same pair once more on turn 104. [Every snap with its prompt evidence and duration](snap-attempts.csv)

In game two a genuine loose-to-vase sibling pair scored 1.0 on turn 13. Mistral made 21 later snaps, all on other pairs. In game five a genuine loose-to-vase sibling pair scored 0.9137 on turn 62. All 45 remaining actions were inspections. These pairs were checked against the private verifier data offline.

[Final 3D replay](final-trial.mp4) · [Five-game timing plot](solve-times.png) · [Scores and token counts](scores.jsonl) · [Agent’s strategy notebook](vase-repair-skill.md)

## Protocol

Five distinct Voronoi fractures each have ten total shards, three anchors and seven loose pieces. One local Mistral 7.2B model plays all five games. Each game allows 480 real seconds to initiate actions. The clock for the score advances only by simulated movement and operation costs. The game ends early on completion. Games one through four are practice and game five determines the score. The agent writes its plan and reflection for every fracture. It carries the notebook into the next game.

Mistral chooses the verb and both faces. The structured decoder writes the exact deterministic price immediately after the chosen face ID. For a placement it writes both prices, success followed by failure. The model then emits its approval and its prediction of the total attached loose pieces. The environment reads one JSON reply, verifies the price, and consults the private sibling verifier only for an approved exact test. A cancelled action has zero cost. The observer keeps the original wire text and the normalized action, including the approval and prediction, and accounts for model tokens once. The agent's complete private history uses columns to reduce repeated field names.

The initial implementation included the full price table in the prompt. Ollama truncated it during a preliminary attempt. That attempt was set aside. The series uses prices supplied by the decoder and fresh state with an empty notebook. The first corrected trial began with a 3,476-token decision prompt. In its first 13 completed actions, 11 inspections and two snap attempts used 13 replies. Ollama reported an average of 1.57 seconds per reply during those opening decisions. Both puzzle size and the interaction protocol differ from the earlier five-game trial.

[Fracture hashes](fractures.jsonl) and [model sandbox check](isolation.json). The live runner writes its ledger, notebook and final replay under `runs/llm/solo-ten-combined/model-games`. The fifth-game replay is 30 seconds at 60 fps. Each game started with an empty action history. The reset audit checks pre-existing anchor seams against the sibling map of each new fracture.
