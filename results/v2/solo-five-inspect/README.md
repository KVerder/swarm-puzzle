# Five fresh solo Mistral games

Fracture seeds 93001–93005 generated five new connected 30-shard Voronoi puzzles. Each had three anchors and 27 loose shards. All five public fracture hashes differed from the 25 previous distinct hashes in this checkout. Mistral ran alone with the same version-three manual, the inspect_edges command, full private action history, affirmative cost approval and a separate pre-execution attachment prediction. Only game five was scored. Before each game the agent received its private strategy notebook. After each game it saw the recorded history and wrote a reflection. Both exchanges are archived.

Each full game admitted decisions for 285 real seconds and finished its pending action. The simulated clock charged physical movement and operation costs. A game with pieces still loose has no solve time.

| Game | Inspections | Distinct face pairs | Source shards | Target shards | Snap attempts | Shards attached | Simulated seconds elapsed | Real seconds including model calls |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 50 | 38 | 1 | 7 | 2 | 0 | 24.211 | 355.2 |
| 2 | 48 | 42 | 1 | 8 | 0 | 0 | 17.881 | 304.4 |
| 3 | 48 | 44 | 1 | 8 | 0 | 0 | 17.877 | 308.9 |
| 4 | 47 | 44 | 1 | 8 | 0 | 0 | 17.511 | 305.8 |
| 5 | 48 | 45 | 1 | 9 | 0 | 0 | 17.861 | 311.0 |

## What changed over the games

Mistral chose face 0.0 as the source of all 241 inspections. This ID named a freshly generated face on each fracture. Within a game the agent broadened the set of targets. It used seven target shards in game one and nine in game five. Rechecks fell from 12 to 3. None of the 241 inspected pairs were siblings. The highest reading across the five games was 0.4533 on a bench target; the highest for an open vase target was 0.1576. The puzzles each started with 14–19 legal correct snap options, according to the offline verifier.

Both snap attempts occurred in game one. Both targeted 0.0 against 19.0 after a reading of 0.0. The second repeated a known exact rejection. Both pieces returned correctly, and games two through five ended without a snap attempt. The later strategy plans correctly described the direction of edge similarity but continued to suggest that a failed snap might succeed later. The exact verifier gives the same verdict on those faces each time. The behaviour supports greater target coverage. These five trials offer no evidence of learning to place pieces.

## Predictions and cost

| Game | Correct attachment-count predictions | Predictions logged | Noisy readings of tested sibling pairs | Tokens this game | Cumulative tokens |
|---:|---:|---:|---:|---:|---:|
| 1 | 14 | 52 | 0 | 1,216,459 | 1,216,459 |
| 2 | 26 | 48 | 0 | 1,199,612 | 2,416,071 |
| 3 | 24 | 48 | 0 | 1,201,956 | 3,618,027 |
| 4 | 22 | 47 | 0 | 1,198,167 | 4,816,194 |
| 5 | 27 | 48 | 0 | 1,197,042 | 6,013,236 |

Tokens count prompt and generated tokens for planning, decisions, cost approval, prediction and reflection. The five games took 26 min 25 s of measured compute time; from the first configuration to the completed final render took approximately 27 min 23 s. The JSON read-back probe is separate. The observer reconstructed each final state, checked ownership and consent, verified all charged prices and compared predictions with realized attachments.

## Evidence

- [Before and after strategy notebook](vase-repair-skill.md)
- [Action-by-action public histories](agent-history)
- [Motion, exploration, predictions and exact-snap audit](behaviour.json)
- [Fracture seeds and public hashes](fractures.jsonl)
- [Pinned model and quantization](model.json)
- [Five trials’ original decision, approval, prediction and strategy exchanges](model-records.tar.gz)
- [Score ledger](scores.jsonl)
- [Final 3D replay](final-trial.mp4)

The full series held the game-one interface constant. The new [action contract](../../../docs/ACTION_CONTRACT.md) was exercised separately. In a frozen read-back probe on the first inspection and first failed snap, Mistral correctly reported similarity or exact verdict and the attachment delta in both formats, two of two for each. This small check establishes compatibility. It does not measure a change in solve rate. [Original probe packets and replies](receipt-readback.jsonl.gz)
