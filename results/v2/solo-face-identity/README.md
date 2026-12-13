# What determines Mistral’s choice of face?

Mistral repeatedly started inspections with face `0.0` in five solo games. This experiment replayed specific decisions to distinguish three explanations. The model could be following the text of the ID, a face’s position in its inventory, or the face it had already been working on. A separate experiment tested whether a strong inspection reading leads directly to an exact placement attempt.

## Which source does the model choose?

Each of five fractures supplied the opening decision and decision 12. We submitted each frozen state to the same Mistral model with three sets of IDs, two inventory orders and two independently chosen orders for the operands in the JSON command schema. The three ID variants used the original numbers, exchanged the entire prefix of shard 0 with another held shard, or assigned random alphabetic IDs to all shards and faces. Shard membership stayed visible. All recorded actions, readings and private notes in the observation followed the aliases. The actor saw its own prior work. The prompt included no sibling map.

The table shows the conditions with both inventory and schema operands shuffled. Each cell counts choices on five different fractures. “Original face” is the physical source of the archived decision, even after relabelling.

| IDs | Opening chose first row | Opening chose original face | Turn 12 chose first row | Turn 12 chose original face |
|---|---:|---:|---:|---:|
| Original numeric | 5/5 | 0/5 | 0/5 | 5/5 |
| Numeric with literal 0.0 moved to another shard | 5/5 | 0/5 | 0/5 | 5/5 |
| Opaque | 4/5 | 0/5 | 0/5 | 5/5 |

When the literal moved to a different shard, Mistral selected that literal on zero of these ten choices. At opening, the first shuffled operand in the decoder, the first visible inventory row, the original face, and the face renamed 0.0 were all distinct. None of the 15 opening choices took the decoder’s first source.

In the main experiment the visible outline hints followed the inventory order. An additional ten opaque-ID decisions placed an unrelated face first in the outline hints while preserving the inventory and decoder order. Opening choices then followed the first inventory row on 2/5 fractures and the first outline hint on 0/5. At turn 12 the original face still won 5/5. The opening choice is sensitive to presentation. The later choices are consistent with continuing work on the source named throughout the action history. Its geometry, inspection history and strategy were never varied independently.

The 120 main replies comprised 113 inspections and seven snap proposals. Seventeen replies named two faces of the same shard. A schema-valid proposal can still be physically invalid. Each transformed schema was mapped back and verified to express the same commands as the archived schema. No proposals were executed. The unchanged prompts reproduced the archived source in 10/10 cases and both operands in 7/10. The opening and turn-12 measurements use the same five fractures.

## What if a comparison actually reports 0.95?

For each fracture, we took the decision immediately after the first inspection of another loose shard and the decision immediately after the first inspection of a vase face. We replayed each state twice. One prompt contained the original low score. The other recorded 0.95 in the fit ledger, recent events and action history for that same pair. Both used the revised manual, which explicitly describes 0.95 as strong evidence for an exact test. The matching join or snap was selectable in every schema.

| Evidence | Exact join on the measured bench pair | Exact snap on the measured vase pair |
|---|---:|---:|
| Original measurements | 0/5 | 0/5 |
| Artificial 0.95 | 0/5 | 0/5 |

All ten high-reading decisions chose another inspection. Seven chose a new comparison and three rechecked the same pair. This measures the immediate decision only. The artificial reading conveys no information about the real sibling relationship. The action grammar placed the inspection verb first in all of these prompts. Verb ordering and the information carried forward from inspection-heavy histories remain possible contributors.

## How far did the real search get?

Every sibling of the repeatedly held face was on another loose shard and available to inspect. The counts below exclude faces on the source shard. Distinct targets count each face once per game.

| Fracture | Distinct bench targets inspected | Eligible bench targets | Distinct vase targets inspected | Open vase targets |
|---|---:|---:|---:|---:|
| 1 | 33 | 146 | 5 | 16 |
| 2 | 36 | 155 | 6 | 14 |
| 3 | 27 | 146 | 17 | 17 |
| 4 | 37 | 151 | 7 | 19 |
| 5 | 29 | 140 | 16 | 16 |

Across 241 actual inspections, 183 used two loose pieces and 58 targeted the vase. The best measured similarities were 0.4533 on the bench and 0.1576 on the vase. No inspected pair was a sibling. Two exact snap attempts in game one tested the same zero-reading pair and both failed. [Five-game report and original event archive](../solo-five-inspect/README.md)

## Reproduction and timing

The replay submitted 150 individual decisions with temperature 0, seed 42 and a 16,384-token context. The longest submitted prompt across the three experiments used 9,903 tokens. Model identity and size are recorded in [model.json](model.json). Normalized choices and exact requests and replies are available in [choices.jsonl](choices.jsonl), [packets.jsonl.gz](packets.jsonl.gz), [cue-order-choices.jsonl](cue-order-choices.jsonl), [cue-order-packets.jsonl.gz](cue-order-packets.jsonl.gz) and [inspection-evidence.jsonl.gz](inspection-evidence.jsonl.gz).

Extract the original trial logs from the five-game archive. Run `scripts.probe_face_identity` with the extracted directory, an empty output directory and `--host` pointed at the pinned Ollama instance. Run the same module with `--cue-order-control`, then `scripts.probe_high_inspection` with the same paths. Use the repository root as the Python module path.

The five full games allowed 285 real seconds each to initiate actions. Each executed inspection required three sequential model replies. Measured across the 241 inspections, the replies averaged 6.026 real seconds combined. Prompt evaluation accounted for 5.324 seconds and generating output for 0.506 seconds. The simulator charged an average 0.372 simulated seconds for the movement and inspection. The CPU benchmark in [timing.json](timing.json) separately replayed all 241 measurements three times with the original segment geometry and a fresh pair cache for each pass. It checked every clean score and noisy reading against the archive. These timings exclude file loading, logging and model inference. [Benchmark source](../../../scripts/profile_solo_inspections.py)
