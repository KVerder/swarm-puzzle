# Decision evidence and opportunity costs

The [packet intervention](../packet-development/README.md) changed only the requirement to return a packet, preserving every input token in the paired comparison. This follow-up uses the assisted controller at [0f21f6f](https://github.com/KVerder/swarm-puzzle/commit/0f21f6f6881f1e73c1063207af8b0f819d935efe). It keeps the entire view, adds a list of current physical pieces and restates each known exclusion beside the exact target ID. The player chooses among all available actions. Only the observer has the physical answer key.

## Instruction following

Both runs used the production adapter, one slot and public station seeds. The seeds differ. Compare Mistral to its own earlier run on 137. The Gemma run on 559 tests transfer to a new public seed. Neither is private qualification.

| Controller | Both slots correct | Correct work | Requested packet exact | Unwanted sends | Invalid |
|---|---:|---:|---:|---:|---:|
| [Mistral 7B Instruct v0.3](finalM.json) | 298/512 | 468/512 | 162/192 | 165/320 | 23/512 |
| [Gemma 4 12B](finalG.json) | 512/512 | 512/512 | 192/192 | 0/320 | 0/512 |

* Both models produced all 512 packet objects. Mistral sent on all 192 explicit requests, including all 128 exact relay and parallel instructions. It selected the correct request for a piece on only 34 of 64 presentations. Its unwanted sends made success on the joint task much lower than on work alone.
* When only measurements changed, Mistral correctly selected both sources on 30/32 fine and 27/32 coarse evidence pairs. A correct public target and a legal alternative were available in the negative-evidence tests. It still attempted 13 previously failed pairs and ten pairs excluded by low scores. The validator blocked these attempts. Gemma selected both correct sources for every decisive pair and preserved the answer under irrelevant reversals.
* The arithmetic assistance changes the construct. A correct answer now requires reading the labels and binding IDs to one another. The display does the interval arithmetic. It never proves a match. These results support evaluating the combined controller, and cannot establish unaided spatial reasoning.

## Replay of the original messages

The original [game](../display-sensitivity/README.md) had 25 decisions that sent a request or text, or had a live incoming request. Freeze each opening, including incorrect earlier claims. Repeat once per display with the same decision seed. No replayed message changes the next observation. The revised prototype gave the same user text and grammar as the implemented display on all 25 of these observations and 224 other diagnostic presentations from public seed 422.

An inventory-only label led to eight texts. Three listed IDs unsupported as pieces. Adding the pair-specific evidence produced six texts with two unsupported lists. Both echoed the sender's previous text. Player 1 had piece 9 and repeated a list including faces 27, 0, 18, 224 and 10. Player 10 had no pieces and repeated 139 and 162. Those numbers may refer to faces. These are human readings of ambiguous free text. They cannot count as verified inventory, acceptance or transfer. The next game starts with empty histories.

| Retained development log | SHA-256 |
|---|---|
| Inventory only | `db9cb453df0d1471b3983a4fe3699780c869de1a5d5538a30df02d67ef7ba36d` |
| Revised, 25 decisions | `006212d7278c4c97bf834cbe1f1fab51acdda63f5678c11c48b4f817a0929cb7` |
| Revised, 224 decisions | `12cb41059300c5a67ef28f1d3a7db5fd30afc79f142fca20186812a9825524fe` |

## Voluntary play on the same fracture

The two complete development games start from demo seed 513, first shuffled cell, 14 contexts, 24 simultaneous rounds, one inference slot. Both use Gemma 4 12B Q4_K_M. The only adapter input change was the display, with its evidence and inventory lines. Once actions differ the game states diverge. These are two trajectories on one deliberately reused development problem. They provide no estimate of average improvement or network effects.

| Metric | [Previous display](visual14.json) | [Revised display](clarified14.json) |
|---|---:|---:|
| Attached loose pieces | 34/42 | 24/42 |
| True snap proposals | 41/270 | 31/240 |
| True proposals lost before testing | 7 | 7 |
| Physical failures / physical tests | 176/210 | 148/172 |
| Wrong attachments | 0 | 0 |
| Failed source pieces later attached as source | 26/34 | 17/35 |
| Invalid decisions | 2/336 | 9/336 |
| Inspections | 34 | 66 |
| Direct forwards to addressee / opportunities | 15/16 | 12/13 |
| Indirect forwards of pending cards / opportunities | 13/218 | 3/280 |
| Distinct survey openings / actionable pieces | 17 / 15 | 12 / 11 |
| Incoming requests ever feasible / seen | 0/4 | 12/22 |
| Physical handoffs | 0 | 0 |
| Texts | 12 | 0 |

The revised display coincided with 26 requests, half for a specific piece. Seventeen expired, two became obsolete and seven were still open when the game ended. There were three attempted retries of failed fits and six attempts to repeat inspections. The environment blocked all nine before testing. All 15 forwards occurred in the first three rounds. All 11 cards initially one hop away opened, one of 28 two-hop cards opened, and none of the three three-hop cards did. A perfect exercise score did not carry over to choosing good actions without instructions.

## Physical decisions on frozen openings

The [comparison script](../../../scripts/v31_frozen_work.py) takes the actual pre-arbitration observations wherever the player made a valid snap proposal. It applies each scripted control to exactly those observations including prior failures. Random controls use the original decision seed. The observer scores proposed pairs before the referee awards contested targets. This avoids changing another player's environment. It says nothing about later actions.

| True pairs proposed | Previous, 270 proposals | Revised, 240 proposals |
|---|---:|---:|
| Any true proposal was possible | 248 | 212 |
| Uniform legal snap | 1 | 1 |
| First overlap | 19 | 14 |
| Random overlap | 19 | 13 |
| Random close-centre bin | 21 | 18 |
| Gemma | 41 | 31 |
| Fewest alternatives | 48 | 61 |
| Distance with ambiguity penalty | 49 | 53 |

Gemma agreed with the first-overlap policy on only nine proposals in each game. The model used the interval chart but often chose a plausible yet ambiguous pair. In both games a simple policy that counted competing possibilities proposed more true pairs. This motivates testing how the chart represents repeated measurements. No scripted move replaces a model action.

To repeat the revised game at the specified revision, set up the server as in the [admission protocol](../../../docs/design-v3.1/model.md) and use a fresh local directory. The first command uses the same simulation and journal entry points as the recorded diagnostic. The second runs without a server.

```sh
python -m scripts.v31_development_game runs/test-game --seed 513 \
  --weights "$WEIGHTS" --server "$SERVER" --url "$URL"
python -m scripts.v31_frozen_work runs/test-game
```

## Deployment and follow-up

The [width benchmark](widths.json) matched 48/48 reference decisions and 96/96 repeats at one slot. Two slots matched 29/48 and 63/96. Four slots matched 24/48 and 54/96. One slot passed at 0.577 decisions per second. No private station cases were issued for this release because voluntary relaying remained weak.

On [84 frozen openings](sensitivity.json) from the revised game, cross all players with rounds 1, 6, 11, 16, 21 and 24. Test each override separately against the original observation, seed and decoding request, allowing only the rendered text and its tokens to differ. Each row uses the same 61 indirect and ten direct opportunities, and the same 65 views with a true snap available. Pending forwards count only unopened cards for loose pieces. Prompts were temporary overrides. Their logs cannot qualify a release.

| Display | Indirect pending forwards | Direct to addressee | True proposals / snaps | Invalid | Work changed |
|---|---:|---:|---:|---:|---:|
| Unchanged | 0 | 9 | 7/60 | 2 | 0 |
| Relay wording | 26 | 10 | 6/60 | 1 | 32 |
| Merge rows and mark prior inspections | 0 | 9 | 7/61 | 3 | 36 |
| Counts of alternatives with relay explanation | 39 | 9 | 7/69 | 2 | 40 |
| Relay wording and inspection cost | 27 | 10 | 6/64 | 2 | 37 |
| Three ambiguity levels with relay wording | 37 | 10 | 7/68 | 1 | 50 |

The simplest routing change labels a nonadjacent address “via relay” and explains what a neighbour can do. It leaves the destination, route and silence choice open. It also changes 32 work choices. The model picked six true proposals in place of seven. Row merging cut input tokens by about 8% but did not improve geometric choices. Avoid additional assistance that does not help these decisions. Verify voluntary delivery in a fresh full game with the routing change before considering formal admission.
