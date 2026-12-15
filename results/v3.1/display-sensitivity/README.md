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

## Next checks

Run C through the actual journal and verify it offline. Reproduce all 512 public station calls. A private test requires its own frozen code, deployment checks and independent commitment. The network study also requires completion in solo and cooperative games. Preserve every failed test, use fresh cases for a replacement and keep development fractures excluded.
