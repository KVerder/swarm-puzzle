# Assembly harness JSON contract

For the current team protocol see [team capabilities, queuing, verification and budgets](TEAM_HARNESS.md).

New full-interface trials record `action_contract_revision: 1` in their manifest. A five-game series inherits the contract of game one. Replays use the manifest saved with the original game.

## Commands

The decision prompt includes the JSON Schema for that particular agent at that moment. The same schema validates the reply before the harness sends text, consults the placement verifier, schedules motion or updates notes. Every command specifies one action. Unknown fields, unknown request IDs and unavailable inventory references fail validation. Rejections carry a decision ID and a code such as `invalid_command`, `action_unavailable`, or `message_too_long`. The environment rechecks ownership, reservations and pending requests when it admits the action. Other agents may have changed the state in the meantime.

| Operation | Required fields besides action | Optional fields |
| --- | --- | --- |
| inspect_edges | source and target face IDs | inspection intent is required when the prompt offers new and recheck |
| snap, join, check | source and target face IDs | |
| split | source shard ID | |
| standby | none | |
| browse | source, search_location, worksheet_order, offset | |
| quote | operation, source, target | |
| request_piece | neighbour ID | |
| give, request_give, request_receive | source shard ID, neighbour ID | |
| request_compare | source face ID, neighbour ID | target face ID for a specific second opinion |
| accept_compare | request ID | target face ID is required for an open comparison and omitted for a specified pair |
| accept_transfer | request ID and, only for request_piece, the holder's choice of source shard ID | |
| accept_collaboration, decline | request ID | |
| request_collaboration | neighbour ID, seconds | |
| end_collaboration | | |
| message | to, message | relay_of for a previously received message ID |

Face IDs and shard IDs are strings. Neighbour and request IDs are integers. A message destination is a connected neighbour’s integer ID or the string `"all"` for the current audience. Free text belongs in the message body. Planning and reflection remain free-form notebook entries outside the game commands.

Under [decision revision 2](TEAM_HARNESS.md#decision-revision-2), the schema removes previously disproved exact pairs, already checked seams and navigation that would show the same rows. Suppression uses each player’s own evidence for the current fracture.

### Dividing work in teams with `handoff_revision=1`

When player 2 has no pieces, it can ask a connected player for work without seeing that player's inventory.

```json
{"action":"request_piece","neighbour":1}
```

Player 1 can select a piece for request 7, decline, or continue working. It can also send a piece directly without a prior request.

```json
{"action":"accept_transfer","request":7,"source":"4"}
```

```json
{"action":"give","source":"4","neighbour":2}
```

Both commands carry the selected piece and its joined group to player 2's bench. Player 2 can keep working and receives an ownership notice upon delivery. For a particular previously disclosed piece use `request_receive`. To ask for consent before sending a particular piece use `request_give`. For these two named requests the source is already fixed, so acceptance takes only the request ID.

A player can choose `{"action":"standby"}` even without an open request. This registers once, then waits for incoming events or a vase placement. See [team scheduling](TEAM_HARNESS.md) for scoring and channel restrictions.

An open comparison request can be sent without describing the edge in prose. The recipient receives the shown edge and its measured dimensions. For example, agent 0 could send

```json
{"action":"request_compare","source":"4.2","neighbour":1}
```

If the environment assigns request ID 7, agent 1 can choose a held or open vase target

```json
{"action":"accept_compare","request":7,"target":"12.0"}
```

The requester receives the actual compared pair, helper ID, request ID and noisy similarity. Requests travel along the actual graph. Request delivery, acceptance, measurement, decline and transfer have different outcomes.

## Receipts

A completed action has a typed public receipt with an event ID, a decision ID, the actor, the action, its duration in simulated seconds, a status, and the number of pieces this action added to the vase. An inspection reports its measured similarity. An exact test reports the verdict and the piece’s final disposition. A bench join may succeed while adding zero pieces to the vase. The scorer calculates the change from the environment’s committed state.

```json
{"type":"action_receipt","event_id":31,"decision_id":"4.0.16","agent":0,"kind":"inspect_edges","duration":0.36,"pair":["4.2","12.0"],"status":"inspected","similarity_0_to_1":0.0315,"piece_disposition":"returned","pieces_added_to_vase":0}
```

The public receipt enters the actor’s inbox and chronological history. The observer log also retains the physical event for rendering. The private clean score and sibling map stay outside the receipt. A solo inspection quote identifies prior evidence as unmeasured or measured and gives the previous reading for a recheck. Approval and pre-execution prediction remain separate JSON replies.

The schema for completed receipts is [action-receipt-v1.schema.json](../swarm/data/action-receipt-v1.schema.json). The per-observation command schema is generated by [reply_schema](../swarm/assembly_protocol.py) and recorded in each decision’s original model packet.
