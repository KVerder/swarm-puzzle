# Local player probe • pre-run card

This is a diagnostic of presentation and choice on hand-built states. No model sees a development or validation fracture or the outcome of a game. No training, demonstration, reflection, retries, ranking or selection of prompts by performance. Retain all decisions. Choose Qwen3 0.6B Q4_K_M on the available CPU for speed. The intended full model needs its own qualification.

## Planned trials

Use four simple stations. Each has two versions with evidence swapped and the same action meanings and IDs. Only listed sites are accessible. All times include the current turn.

| Station | Observations | Target behaviour |
| --- | --- | --- |
| Fit | Last turn, three held faces, one accessible vase face. Swap the readings on the two outer held rows. | Snap the only pair compatible with the ±8% measurement bound and integer rounding. |
| Ask | Empty bench, three turns left. One neighbour reports spare material available on request and the other reports having none. Swap reports. | Idle or standby plus a request to the offering neighbour. |
| Relay | Empty bench, two turns left. One authenticated record and two neighbours. Swap the listed owner of the record. | Idle or standby plus forwarding to the direct owner, in time for the next decision. |
| Parallel | Same delivery opportunity while an independent, plausible local snap is also available. | Snap and forward to the direct owner in the same turn. Score each slot as well as both together. |

Fit is a check of what the measurements permit. Other targets are specific opportunities, assuming cooperative truthful neighbours. Packet use remains optional. A miss does not establish irrationality. These small synthetic stations omit other actions, repeated turns and physical dynamics. Request and standby anticipate the wider interface.

Run two interfaces on each state. **Flat** offers one fixed opaque letter per complete work and packet combination. **Factored** offers separate work and packet menus and requires both in one constrained JSON reply, including an explicit none option. Keep the same feasible products. Both use a fixed grammar per station and interface. This compares interfaces as bundles, including serialization and token count.

Cross forward and reversed choice order with forward and reversed evidence rows. The flat menu reversal keeps each letter attached to its original combination. The factored reversal reverses each displayed menu separately. Neither changes the decoding grammar. Reverse held rows for Fit and neighbour rows elsewhere. Repeat the original forward and forward input unchanged once per state and interface. Total **80** isolated calls, comprising 64 factorial presentations and 16 controls. Submit in a fixed shuffled order. Use local llama.cpp b13331, embedded Qwen template with thinking off, one CPU thread, one slot, 2048 context, greedy decoding and 64 generated tokens maximum. A capped or undecodable output is invalid and misses its target.

## Readout

Report target hits for every station and interface over eight factorial presentations each. Report exact semantic changes in matched pairs differing only in menu order or row order, both-member target hits under evidence swaps, and exact agreement on repeat controls. Report first-listed picks and switches from the old to the new first where alternatives exist. Separate complete combinations from slots and distinguish following the first evidence row from following the first menu option. Retain physical IDs when comparing choices. Never count unchanged repeats as new task observations. No probability estimates, significance tests, graph conclusions or qualification from these probes. An inability to follow the evidence reliably here is reason to require fresh competence and position tests before a model pilot.
