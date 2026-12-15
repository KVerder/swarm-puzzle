# V3.1 display sensitivity

**Development only.** These comparisons use the local Gemma 4 12B Q4_K_M and Mistral 7B Instruct v0.3 Q4_K_M models. They investigate a failure of the [earlier display](../measurement-development/README.md). A blank centre-bin table ended with “No shared ticks” even when the range table contained viable alternatives. The revision removes the empty centre heading and shows one of two facts for every range. If each endpoint has just one overlapping opposite face in this actor’s information, it is isolated. Otherwise the row is crowded. No label uses the private solution. The chart has no ranking or default action. This is still an assisted task, since determining interval overlap and ambiguity requires arithmetic.

## Does the prompt change voluntary play?

Select rounds 1, 6, 11, 16, 21 and 24 of the previous two-scale Gemma game at demo seed 513. This yields 84 decisions from all 14 actors. Replay each opening without advancing the game. Use one serving slot for each new probe. Compare all three rendered prompts after removing the one changed sentence, all other request fields except input tokens, complete observations and inference seeds for equality. Preserve any effects on work. The states share a game and are dependent. A snapshot cannot establish delivery or a solve.

| Packet sentence | Sends | Forwards | To owner | Revisits | Snap choices | True pairs chosen for snap | Work changed from A |
|---|---:|---:|---:|---:|---:|---:|---:|
| A. One packet travels while you work. Choose none to send nothing. | 2 | 2 | 2 | 0 | 73 | 13 | 0 |
| B. You can communicate while working with no loss of a turn. Choose independently. | 6 | 2 | 2 | 0 | 66 | 13 | 28 |
| C. Packets and work happen in parallel. What packet, if any, will help the team? | 20 | 20 | 15 | 5 | 75 | 16 | 30 |

The four additional packets in B were requests for physical shards. The higher sending rate did not translate to more forwarding. C leaves silence open and asks the player to consider the packet. It changes both types of decisions. Any inference must be conditional on that exact wording. This is a reason to keep the presentation identical across graph conditions and study prompt sensitivity separately. It gives no evidence about how often an unaided model would spontaneously communicate.

A separate version putting the action before the packet, also changing some wording, led to 13 forwards and 18 inspections. A prominent explanation of survey addresses gave 42 forwards, 18 revisits and 17 forwards to original addressees. More packets alone are a poor target. [All sampled outcomes, prototype hashes and receipt hashes](frozen.json)

## Do they follow explicit requests?

Each row covers cases 0, 3, 10 and 15 of all eight stations with all four combinations of evidence and order. These are partial public checks and do not satisfy admission. Mistral A and B used the same public seed 137. Gemma A used 137, Gemma B used 422. Only the within-seed comparisons isolate the packet sentence.

| Model | Sentence | Both correct /128 | Correct work /128 | Exact send /48 | Unwanted sends /80 | Invalid |
|---|---|---:|---:|---:|---:|---:|
| Mistral | A | 109 | 123 | 37 | 3 | 1 |
| Mistral | B | 82 | 112 | 41 | 32 | 2 |
| Gemma | A | 128 | 128 | 48 | 0 | 0 |
| Gemma | B | 128 | 128 | 48 | 0 | 0 |

For instance, in Mistral A's request exercise 15 on public seed 137 with the evidence swapped, player 3 offered to give a piece and player 12 said “I must keep mine.” Mistral directed the request to player 12 in both orders. This error occurred with the complete text in the prompt and a legal JSON response. Moving the packet key alone cannot make that choice reliable.

## Ordinary play with C

At `8f7f12b`, one new Gemma game through the real adapter on the same development fracture attached **34 of 42** at round 24. The ledger reproduced every decision, effect, delivery and placement under independent verification. This is one development fracture that had already informed the prompt. It contributes no independent estimate of performance. [Game totals, replay seals, initial distances, and request audit](visual14.json)

* The model made 336 decisions, including 270 valid snap choices, 34 inspections, 30 voluntary idles and two invalid work choices. The validator blocked a repeat inspection attempt on a failed pair and an attempt to snap a different failed pair. Both invalid choices kept the packet slot.
* Of the 270 valid snaps, 60 lost contention before testing. Of 210 actual tests, 176 failed and 34 attached. Seven true proposals lost contention. No wrong fit attached. Thirty-four distinct source pieces had a failed attempt and 26 of those later attached as the source of a snap.
* Of the 89 isolated-row snaps, 23 attached, 23 lost contention and 43 failed. Of the 181 ambiguous-row snaps, 11 attached, 37 lost contention and 133 failed. An isolated local overlap can have an unseen true partner on another bench.
* Thirteen actors sent 43 forwards, 12 texts and four requests. Seventeen distinct surveys opened. Fifteen gave a holder an opportunity to use the new readings. Of the 11, 28 and three cards starting one, two and three hops from the addressee, respectively 11, six and zero reached their original addressee. These distances are computed after play. Of 218 decisions with outstanding sealed records for loose pieces and no adjacent addressee for those records, 20 sent a forward, 190 sent nothing, seven sent text and one requested a piece. In that count, sending any forward counts as activity, even a different card.
* Nobody gave a piece. The four recipients lacked the specifically requested piece at dispatch. It was absent on all nine decision views with an active incoming request. This game reveals no refusal of a feasible request. Some messages claimed ownership of face IDs as pieces. At round 20 player 1 held only piece 9, but listed 27, 0, 18, 224 and 10 alongside it. At round 21 player 10 had an empty bench and claimed pieces 139 and 162. This motivates a separate current-inventory display.
* The complete public seed 422 test gave **511/512** correct actions and **512/512** correct packets. In contention case 13, source 169 scored 922 against a different target. It scored 693 against target 101. The model attempted it on 101 even though source 141 scored 802 there. The validator rejected that work. The public screening rule requires zero invalid decisions. [Audit](assistedG.json)

## Retrospective opportunity check

An observer-only pass over the same sealed game verified the observer’s contact table against the game’s puzzle digest, checked all exposed true pairs against the chart and reconciled all verdicts. Of 306 decisions with a held face, 277 had at least one true snap available before contention. Players proposed 248 snaps in these openings. Only 41 proposals selected a true pair. Of 229 wrong proposals, 207 had a true alternative and 22 had none. Totals include proposals lost before the test. The 53 wrong proposals and seven true proposals that lost arbitration account for all 60 conflicts.

The stricter forwarding count gives 13 of 218 remote-only opportunities. The other seven forwards were for already opened cards or pieces already on the vase. Fifteen of 16 direct opportunities led to a pending card being forwarded to its addressee. These are player decisions, with repeated exposure possible. The four distinct incoming requests were never feasible at a recipient decision.

## Repeatability of this deployment

The native [profile comparison](widths.json) used the same 48 views and three passes per width. One slot matched 48/48 first-pass choices and 96/96 repeats, at 0.589 decisions per second. Two slots matched 28/48 and 64/96, and four matched 29/48 and 56/96. Only one slot qualifies for this profile. This measures server reproducibility. All fourteen players still choose from one common opening state each round. A display change requires a new benchmark.

## Disposition

Do not use this result as a pass. Test current inventory and pair-specific evidence labels under changed display order and independently verify any replacement before starting real trials. The development benchmark can measure deployment stability regardless of the screen's outcome. No private station cohort is used to debug.
