# Measurement and packet development

These are development diagnostics. All prompted exercises below use the public cohort at seed 137. No row counts toward admission. The central question is whether a player follows the observation when the evidence changes, and ignores changes in presentation. In games the player decides whether to communicate at all.

## What went wrong

The optional packet was easy for a constrained decoder to omit. Requiring the field with the same prompt eliminated omissions. The [matched packet test](../packet-development/README.md) also found that Mistral could name a target but often reused a source after its measurements had changed. That separates the interface problem from the geometric evidence problem.

A second intervention draws overlapping area and perimeter intervals on one shared scale. A separate scale shows close centres. The display factors known negative evidence into the rows. We also shortened the guide, put the packet first, put the public target before the held source and the card before the recipient, repeated the exercise as provided, and allowed the tokenizer to supply its native initial token if the template omitted it. These changes were made together. Only the earlier packet comparison isolates a single intervention.

| Model and display | Work correct /512 | Both correct /512 | Exact requested sends /192 | Sent despite silence /320 | Invalid /512 |
|---|---:|---:|---:|---:|---:|
| Mistral 7B, required packet and first updated guide | 256 | 174 | 41 | 0 | 70 |
| Mistral 7B, two scales | 476 | 321 | 165 | 156 | 13 |
| Gemma 4 12B, two scales | 455 | 455 | 192 | 0 | 1 |

[Verified Mistral counts and deployment](mistral.json) · [Gemma counts and deployment](gemma.json)

* Across 64 fine and coarse measurement swaps, Mistral chose the correct physical action on **both** views of 53 pairs. It did so on zero pairs with the first revised guide. Its remaining invalid calls were five repeated failures and eight below-threshold readings. Validation stopped them. It still sometimes mixed operands from different rows.
* The aggressive question about helping the team coincided with substantial unwanted sending on Mistral. Measuring only send rate would have obscured this failure. Distinguish a correct recipient and card from simply producing the required field.
* Gemma chose the correct physical action on 73/128 fit exercises displaying a single range row versus 63/64 with two. The first pattern suggests that missing rows or the second scale’s empty label may be misleading. The cases differ in other ways too. This is a lead for a controlled test.
* The player receives all original readings. Grouping measurements performs numerical reasoning on behalf of the player. The model must still choose, including whether to inspect, attempt a test, join, hand off, wait or send. These are results for an **assisted** model. The grammar still allows all eligible operands. No pair is automatically selected.

## Does ordinary play transfer?

Two earlier Gemma prototypes played the first shuffled game on the same 45-piece development fracture (demo seed 513, random regular degree four). Both used all 24 rounds. The first showed overlap regions without integrating pair exclusions. The second separated previous failures within those regions, added centre bins, changed the prompt and packet order, and ran four concurrent slots instead of one. Both were exploratory and used the same underlying game. Their [summaries and log hashes](games.json) come from reconstructing the openings, decisions, placement curve and final state against the recorded replies. The prototypes used temporary prompt overrides. Their receipts cannot qualify a deployment.

| Prototype | Attached /42 | Invalid /336 | Legal snaps | Lost claims | Failed tests | Forwarded | Delivered | Visible to holder while loose |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Shared range | 13 | 67 | 266 | 85 | 168 | 92 | 23 | 22 |
| Split ranges and centres | 23 | 2 | 322 | 78 | 221 | 82 | 22 | 19 |

The second team proposed 29 true snaps. Six lost contention before testing. There were 29 forwards to a previously visited player. Two cards opened after such a revisit and eight with revisits never opened. Revisited routes could reflect difficulty crossing the graph or a routing mistake. Causal delay cannot be measured from the observed path alone. All 14 players forwarded at least once, but only one text and one piece request were sent. No player transferred a piece. Having the opportunity to use a newly opened record does not establish that it changed a decision.

## How much does the physical selection rule matter?

The [control script](../../../scripts/v31_scale_controls.py) runs six work policies on the first shuffled graph of each of twelve public demo blocks. Each has the same scripted forwarding policy while both games are still live. It checks the actual messages at every common round. Only snap selection changes. If there is no shared range the chart policies fall back to the existing relay script. This is a selected development set, including previously seen problems. Do not use it to estimate effects of network shape.

| Work selection | Completed /12 | Mean attached /42 |
|---|---:|---:|
| Uniform legal snap | 0 | 0.75 |
| First range overlap | 0 | 22.83 |
| Random range overlap | 0 | 20.08 |
| Random shared centre bin with a random range fallback | 1 | 32.50 |
| Fewest alternative partners on both sides | 9 | 40.67 |
| Existing relay script with distance and ambiguity | 10 | 41.25 |

The difference between arbitrary and low-ambiguity choices is large on these cases. An unranked display can expose the number of competing interpretations without prescribing which action to take. Keep first-row and scripted controls separate from the model.

## Reproduction

With the locked project Python environment, run these commands from the checkout used to produce the evidence. Use a new output file. The first command regenerates [all scripted games](controls.json). The remaining commands audit private logs locally. Paths identify the type of retained input required.

```sh
python -m scripts.v31_scale_controls /tmp/controls.json --workers 4
cmp /tmp/controls.json results/v3.1/measurement-development/controls.json
python -m scripts.v31_diagnostics stations runs/v31-development/scaleM/stations.jsonl
python -m scripts.v31_diagnostics stations runs/v31-development/scaleG/stations.jsonl
```

For new public runs, follow the [native model protocol](../../../docs/design-v3.1/model.md) with one slot and station seed 137. The old Mistral held-out cohort remains retired. Keep the later qualification gates unchanged.
