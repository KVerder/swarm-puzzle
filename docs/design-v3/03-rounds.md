# 03 · Simultaneous work, communication and the game clock

## 3.1 What one round means

A round gives every awake player one opportunity to work and one optional opportunity to communicate. A player can inspect a pair and send a message while another player gives them a group. All three effects can succeed in the same round. The recipient can use the arriving pieces at the next decision.

This experiment measures progress under equal **opportunities to act**. One inspection, a transfer along one permitted edge, and a direct placement each occupy one work slot. Real movement distance, server latency, player ID, seat and the number of neighbours have no effect on the duration of a work slot. The interpretation depends on these costs. Moving a group of six pieces in one round is deliberately as expensive as moving one piece. Report the sizes of transferred groups and their frequency.

| Quantity | Contract |
|---|---|
| Initial boundary | Round 0 contains the three fixed anchors, the dealt pieces and the initial private records. All players start awake. |
| Round index | The first decision is in round 1. The main experiment ends no later than round H = 36. |
| State Sᵣ | The complete committed state after round r. The first round reads S₀. |
| Exposure | At most 14 × 36 = 504 logical decisions in a main game. A player cannot donate or bank a slot. |
| Visibility | Everyone deciding in round r sees a projection of Sᵣ₋₁ with the same round number and remaining horizon. The current round is included in the remaining allowance. |
| Arrival | Actions submitted in r finish at boundary r. Results, new possession and incoming text can inform a decision in r + 1. |
| Outcome | A successful snap in round H counts. A group delivered in H ends on the recipient's bench. There is no extra placement turn. |

There is no team-wide decision queue, exclusive partnership, acceptance turn for receiving a piece, continuous movement clock or persistent reservation. A communication edge permits an interaction. It never obliges either player to use it. All players retain access to the common vase, so silent teams can still coordinate indirectly through public progress.

## 3.2 Ownership of state

The game has a single authoritative transition from one committed boundary to the next. Rendering, inference and logging workers can return data to that transition. They cannot mutate the table. A logical decision is keyed by the game, round and player. Repeated transport deliveries for that identity can never produce two actions.

| State | Writer | Who can observe it |
|---|---|---|
| Fixed graph, channel, deadline, priorities and random draws | Study assignment before play | Players see the permitted local interface and horizon. Priority and remote structure stay private. |
| Attached pieces, exposed vase faces, total progress | Table commit | All players observe the same public physical facts. |
| Ownership partition, bench groups and open faces | Table commit | A player sees their own bench. Transfers give both endpoints a receipt. No public inventory roster. |
| Private measurements and disproved pairs | Acting player's verified outcomes | Only that player. Ownership changes do not transfer the previous owner's notebook. |
| Incoming text and request records | Delivery and settlement | Sender and recipient only. A text claim has no authority over ownership, truth or the ledger. |
| Private reminder | The player's optional note, validated independently at commit | Only its author during play. It starts empty and expires with the game. |
| Standby state, optional wake round, next page and receipt cursor | Player's own action and scheduler | The relevant player, plus the offline auditor. |
| Oracle, all players' proposals, conflicts and failure diagnostics | Trusted evaluator and auditor | Offline audit. Give each player only the verdict on their own action and the public consequences. |

The physical piece, its faces and its measurements have different lifetimes. A piece preserves its game-local ID through movement and splitting. A reference to a group identifies its membership at a particular boundary. A personal measurement remains valid for the same unordered face pair for the whole game. A message does not turn another player's report into personal verified evidence.

## 3.3 Round transition

Each phase operates on immutable inputs from the preceding phase. A round either commits all of its effects once or leaves the previous boundary authoritative. A visible input from the current round can never modify another player's action in the same round.

| Phase | Required behaviour |
|---|---|
| 1. Open | Start from Sᵣ₋₁. Combine event wakes from the last boundary with any timers due at the opening of r. Freeze the awake set and the public and private views. Pin each player's permitted menu, displayed order, opening receipt range and observation digest. |
| 2. Choose | Obtain at most one logical reply per awake player. A physically serial inference server may process the batch in any order. Buffer every reply until all required decisions have an outcome. A valid standby player receives no call. |
| 3. Validate | Parse each complete envelope. Validate work, packet and private note independently against the frozen view and capabilities. Reject a changed, stale or foreign operand. Do not consult the hidden partner map during validation. |
| 4. Arbitrate | Identify claims for the same open vase face. Resolve write collisions using preassigned actor priority. Reads are non-consuming. No operation has observed a fit verdict yet. |
| 5. Evaluate | Evaluate admitted inspections, snaps and joins on Sᵣ₋₁. Stage splits and the departures and arrivals of entire groups. An unsuccessful exact test changes only private evidence. |
| 6. Commit physical effects | Construct the new ownership partition and attachment set as one batch. Close every internal seam of the resulting connected assemblies, including seams between groups attached in the same round. Recompute open faces and progress once. |
| 7. Deliver and settle | Deliver valid packets once to the frozen recipients. Resolve old requests against committed deliveries, withdrawals, declines, public placements and expiry. Register and reconcile new requests. Write bilateral status changes. |
| 8. Update private state | Apply private note updates, advance awake players' cursors through their opening views, and add personal receipts and stable evidence. Handle page selection and sleep, then record all new event wake causes. An arrival at the same boundary as standby schedules a wake for the next opening. |
| 9. Seal | Determine terminal status, close any remaining requests if terminal, check invariants, finalize the round digest and publish Sᵣ. A terminal closure creates no new decision. |

No-op rounds with everyone asleep undergo the same time and status checks. They have no model calls. A worker failing to return a transport result leaves the round uncommitted under the [evidence and recovery rules](06-evidence.md). A model that returned an unusable choice consumed its opportunity. Do not call the model again to improve that choice.

### Parsing and legality

The reply has one work choice, one optional packet and one optional private note. An omitted packet means no communication. A missing work choice is invalid for that slot. A reply that cannot be separated unambiguously, including a malformed object, duplicate keys or an invalid outer envelope, consumes the decision as an invalid idle with no packet and leaves the reminder unchanged. Within a separable reply each invalid slot alone is suppressed. No fallback chooses a suggested action.

A note must satisfy the [player text rules](04-agent.md) and fit both 64 model tokens and 256 UTF-8 bytes. A valid replacement commits even if work or communication fails. Empty text clears the reminder. Omission retains it. An invalid note retains it and produces a private validation flag. Record the note disposition and digests of the reminder before and after commit. A note consumes neither action slot, wakes nobody and cannot modify verified evidence.

Each player starts with an empty inbox and a receipt cursor at zero. At opening, record the highest sequence visible to that player and the public revision shown. At commit, advance an awake player's cursor and public revision only through those frozen values, even after a malformed model reply. Sleeping players retain their cursors. An interrupted, uncommitted round advances no cursor. A delivery committed in r first appears as new at the next decision, never in the input that triggered it.

The player receives a bounded explanation, such as an unavailable source, a closed public target, a previously tested pair, an unchanged page or an unavailable request. A reference to any request outside the player's active records receives the same generic unavailable verdict. Report malformed replies separately from valid idling, resource conflicts, failed exact tests and transport failures. A request for a piece somebody else may possess must never query their private inventory during validation.

## 3.4 Work slot

One choice occupies the entire slot. Face IDs identify surfaces, shard IDs identify pieces, and the designated shard in a transfer identifies its entire connected group on the frozen bench. Table eligibility and exact evidence follow [the puzzle specification](02-puzzle.md).

| Choice | Eligibility at round opening | Effect at commit |
|---|---|---|
| **inspect** with source and target faces | Source is an open face on the player's bench. Target is an open face of a different owned group or of the public vase. This player has neither measured nor disproved this unordered pair. | Append the player's stable noisy reading. No movement, attachment, reservation or public announcement. |
| **snap** with source and target faces | Source is an open held face and target is an exposed vase face. No personal exclusion for the pair. An inspection is optional. | If admitted, obtain an exact result. Success attaches the whole source group and scores each member once. A failed test leaves the group unchanged and returns the private verdict. |
| **join** with source and target faces | Two open faces belong to distinct groups on the same player's bench. No personal exclusion for the pair. | Success combines both groups. The merged group can travel together. No points until attachment. Failure leaves both unchanged. |
| **split** with a shard ID | The shard belongs to a held group of at least two. | Remove its incident joins, make the shard a singleton and repartition the remaining members by connectivity. All retain their owner. |
| **give** with a shard ID, recipient and optional request ID | Full interaction only. The owner selects a held shard and a direct neighbour. If a request is named, it must be an active request from that recipient to this owner and the group must satisfy it. | Move the entire source group once. The destination has no capacity limit. Transfer does not consume the recipient's work or packet slot. |
| **browse** with a page ID | Choose an existing, nonempty page of the player's private history. The selected view must differ from the currently supplied view in content, including when IDs differ. | Show the frozen page as the extra archive view at the next awake decision, then clear the selection. Newly arriving events cannot displace the requested contents. |
| **idle** | Always available to an awake player. | Leave the table unchanged. Ask again at the next round if play continues. |
| **standby** with optional wake round | Always available. A specified wake is a whole round strictly after r and no later than H. | Sleep until a qualifying update or the named round, whichever comes first. Without a timer the player can wait indefinitely. |

Each player also has the packet slot in every applicable condition, including on a turn with no held pieces, while browsing, on a failed exact test, during an idle decision and when entering standby. Sleeping players remain addressable. They can be given pieces or sent messages. They do not transmit autonomously.

An inspection of a pair whose target closes this round still returns its opening-state reading. If that target remains unavailable, the old reading remains in the archive but cannot make the closed face selectable. There are two personal exclusions. A completed exact failure rules out the pair. A private instrument reading below 800 also rules it out by the measurement model in §2.5. Record the two causes separately. Each excludes both orientations from this player's future exact actions, even after a transfer back. Another player can test it independently. A collision, invalid choice, partner's statement or reading at least 800 never excludes a pair.

Rearranging loose pieces requires a decision by their owner. A player can pool similar unconnected pieces on a neighbour's bench with repeated gifts. Only an actual exact match creates a rigid group. A visual pile changes neither ownership nor the legal action set. There is no scored seam check because all committed joins are exact.

## 3.5 Conflict rules and conservation

Every loose group has exactly one owner. Only its owner may submit work on it, and that owner has one work slot. Thus two valid commands cannot mutate the same loose group. If this occurs, halt for a state or validator error. The only competing physical write in the specified interface is a claim on the same public target face.

| Concurrent choices | Resolution |
|---|---|
| Two or more snaps to the same open vase face | Highest priority among eligible claimants gets the exact test. Every other claimant gets a contention receipt and no fit verdict. A failed winning test cannot close the face, but another successful placement can close it incidentally. No fallback winner. |
| Snaps to two distinct open faces on the same attached shard | Evaluate both against the opening state. A success on one face never excludes an independent success on the other. |
| Inspection and snap directed at the same vase face | Both may proceed. The inspection consumes no reservation. The snap may close that face at commit. |
| Several inspections of one vase face | All eligible inspections proceed using each actor's private reading for their chosen pair. |
| A split and an inspection of the very same bench group | Impossible in a valid batch. One owner cannot issue both and a peer has no cross-bench read. A split on one bench and a legal inspection on another can proceed. |
| A gives to B while B acts on its own bench or the vase | Both can finish. Incoming members do not enlarge B's opening group or alter B's operands. |
| B gives to C while A gives to B | B can give only a group it already owned. A single shard moves at most one hop in a round. |
| A and B give to each other, or several players give to B | Take all departures from the frozen ownership map and apply arrivals to the residual map. Cycles and multiple arrivals are legal. |
| A successful gift and an invalid packet, or a contended snap and a valid packet | Apply each slot's own result. Invalid commentary cannot cancel a gift. A valid message still travels after a lost contention. |

Generate a complete permutation of player IDs for each block and round independently of graph, messages, response order, fixture truth and action choices. Use that round's earliest claimant in the permutation for every contested target. Reuse the same permutation across the block's conditions. Do not regenerate it when players sleep. The observer retains the permutation for replay. Contenders learn only their own disposition. Keep contention rates as outcomes because communication may prevent or create collisions.

A success on a snap that closes incidental seams can never capture a different group's loose pieces. Only the membership of the admitted, successful source groups is added to the vase. After each commit, check the following equalities and constraints.

* Every shard belongs to exactly one of the attached set or one player's loose groups. The three anchors remain fixed. Ownership and group membership agree.
* The increase in attached count equals the sum of the opening sizes of successfully snapped groups. The scored total is monotone and lies between zero and 42 in the main study.
* The change in a player's loose count equals shards received minus shards sent minus shards attached by that player. Count all members of every transferred group. Joins and splits conserve the count. A transfer preserves the membership and internal seams of the group.
* No transfer uses a non-edge. Each transfer record matches exactly one departure and one arrival. An arrival may coexist with any legal action by its recipient.
* Each committed round has one logical decision per awake player, one work outcome, one packet outcome and one note disposition per decision, and no decision for a sleeping player.
* Every new verified exact failure or measurement is supported by its own admitted test. Receipts, pages and messages cannot introduce a new physical fact.

## 3.6 Communication and requests

| Condition | Permitted packet choices | Material exchange |
|---|---|---|
| Blinded silent | None | None. Omit neighbour identities, channel-specific requests and edge counts from the player view. |
| Messages | None or **say** | None. A verbal request is plain text and gives no new physical permission. |
| Full | None, **say**, **request_piece**, **decline**, **withdraw** | Direct **give** through the separate work slot. |

The packet slot can address one direct neighbour per round. In the full condition the work slot can independently give one group to the same or a different direct neighbour. Receiving is passive and does not reduce future slots. A degree-six player can receive six incoming packets and six gifts in the same round, while sending a packet and making a gift themselves. This bound applies to peer traffic. System receipts, including request status changes, are accounted separately. Greater connectivity expands the choice of recipient and the potential incoming load. It does not increase the sender's bandwidth.

**Say.** Specify the recipient and nonempty plain text of at most 48 tokens under the pinned model tokenizer and at most 192 UTF-8 bytes. Count only the transmitted text, with no template or special tokens. Whitespace-only and overlong text fail validation. The scheduler supplies the authenticated sender, recipient and transmission round. Free text has no trusted sender field or executable effects. A player may quote others to a neighbour using its own future slot. No automatic forwarding, delivery to all neighbours or machine-generated reply is available.

**request_piece.** Specify the neighbour and optionally one desired shard ID. Omitting the ID asks for any group the recipient is willing to release. A named ID can be any identifier in the public shard namespace except one already attached or held by the requester. The namespace runs from S00 to S44, including on small fixtures where some labels are unused. A player may be mistaken about the recipient's holdings. The system opens the same request regardless of that player's actual holdings or whether the label is in use.

**Decline and withdraw.** A recipient may decline an active incoming request. A requester may withdraw an active outgoing request. Each action names one request ID. Its authenticated other endpoint is the sole packet destination. Both actions consume the sender's unicast slot. The system never declines on behalf of a player whose bench is empty.

**Delivery.** A player can give any owned group to any neighbour in the full condition, even without a request. Attaching a request ID identifies which incoming request the sender intends to satisfy. A named shard request is satisfied by any group containing that shard, whether the referenced member is the group's representative or another member. No automatic transfer follows a request. Sending the same shard ID in a text message has no physical effect.

### Request identity, clocks and settlement

The unique origin of a request is its game, sending round, requester and recipient. Expose a stable opaque request handle only to these two players. A handle cannot reveal how many other conversations exist. Permit one open request per ordered pair of neighbours. Opposite directions are independent. A duplicate is invalid even when the desired piece changes or the old request is about to expire. A replacement can be sent at the first decision after closure.

A request sent in s is delivered at boundary s. The recipient can act on it in rounds s + 1, s + 2 and s + 3, subject to H. These are global response rounds. An ignored request does not suspend its timer. Show the last response round and remaining global chances including the current round to both endpoints.

The audit distinguishes the scheduled maximum, the number of completed rounds opening with the request active, the subset in which the recipient was awake and saw it, and the further subset in which that recipient could legally give a matching group. Count each round once even if several groups qualify. Record actual responses separately. Neither feasibility nor the other player's wake state appears in the requester's view.

At settlement, process each existing request against the same batch of effects. Select exactly one closing disposition by the first applicable row. Preserve every simultaneous attempted control packet in the audit, even when the final status differs from the attempted operation.

| Precedence | Disposition | Condition |
|---|---|---|
| 1 | Fulfilled | A committed gift from the addressed neighbour to the requester satisfies the request. This includes an unreferenced qualifying gift. |
| 2 | Withdrawn | The requester sent a valid withdrawal. |
| 3 | Declined | The addressed player sent a valid decline. |
| 4 | Obsolete | A named shard has just been publicly attached. |
| 5 | Expired | The third response round has finished. |
| 6 | Closed at termination | The game just ended with an otherwise pending request. |

If no row applies, keep the request open. A withdrawn request cannot undo simultaneous physical work. A different player's private delivery never closes an unrelated conversation through an automatic inventory check. The requester can explicitly withdraw if the need has disappeared. No valid request can reopen once closed.

For a **new** request, evaluate simultaneous events specially. If the addressed neighbour independently gave a matching group in the same round, settle it as a coincident delivery. Both sides see that the need was met, and the observer excludes the event from responses caused by prior visibility. If a requested piece became publicly attached, close as obsolete. Otherwise open the request and apply terminal closure if necessary. A request made in H is permitted and costs the packet slot. It has zero possible response rounds. A request made in H − 1 has at most one. Neither is a three-round timeout.

Notify both endpoints of the final disposition exactly once. A control packet overtaken by a higher-priority effect receives the same resolved status. Do not create a second status event that retriggers a wake. Count a request with a qualifying delivery as matched. Even a qualifying transfer with an explicit reference cannot establish the sender's underlying intent. Report explicit references, unreferenced matches and coincident deliveries separately.

## 3.7 Standby and termination

Standby is voluntary. The scheduler cannot impose it on an empty bench or when an inspection menu is exhausted. Players may deliberately remain awake by idling. Entering standby costs the current decision. The earliest subsequent decision is the next round.

| Cause | Wake rule |
|---|---|
| Incoming text, new incoming request or transferred group | Wake the recipient at the next opening. A sleeping player is never an invalid recipient. |
| Request closure | Wake both endpoints, including the requester when no reply was received before expiry. |
| Any newly attached shard | Wake every sleeping player at the next opening. New public faces or score information may change the best action. |
| Chosen wake round | Wake before the named round's observation is constructed. |
| The player's own standby acknowledgement, outgoing message receipt or creation of their own outgoing request | Leave asleep unless another listed cause applies. |
| Private activity elsewhere, a failed snap by a peer or an unchanged round | Leave asleep. Such a wake would reveal information. |

Evaluate new events against the opening observation cursor, including updates committed in the very round in which a player chooses standby. Record the causes due for the next opening. At that opening, add any timer due for the same round before clearing the subscription. For example, a request expiring at boundary 10 and a timer for 11 produce a single wake at 11 with both causes. An earlier wake cancels a later timer. Preserve the full set of causes for replay. The agent must choose standby again to resume sleeping. An old receipt cannot wake the same player repeatedly.

Apply the following terminal rules to the resulting boundary in order before sealing the transaction.

1. **solved** if all loose pieces have been attached. Record the first such boundary as the solution round, including a solution in H.
2. **horizon** if r equals H with an unfinished vase. Leave the solution round absent.
3. **quiescent** if everyone is voluntarily on indefinite standby, no wake is due, no requests are open and no other scheduled update can occur. Leave the solution round absent. Preserve the incomplete score.
4. Otherwise continue. If all players sleep while a timer or request remains, materialize the required empty rounds, including any expiry checks, without invoking a model.

Terminal requests close without waking a new batch. No timer, blocked request or late response extends H. For a solved or quiescent game, carry forward the final physical progress through H in the analysis only. Distinguish carried-forward observations from actual simulated rounds. A server failure cannot become a valid early stop.

## 3.8 Acceptance examples

All cases below can be exercised with scripted decisions and a tiny fixture with known partners. Each case must give the same committed physical, communication and scoring history with inference workers returning in forward order, reverse order or arbitrary batches. Model service timing is free to change.

| Case | Scenario | Required observation |
|---|---|---|
| R01 | A has no pieces, requests any group from B and enters standby in 4. B inspects in 4 and gives in 5. | B sees the request at 5. A spends no decision in 5. A wakes in 6 with the group and one matched status. |
| R02 | B sends a two-piece group to A while A snaps its own three-piece group successfully. | The score rises by three. A owns the arriving two pieces at the next decision. Only B spent a transfer slot. |
| R03 | A, B and C each give an existing group around a triangle. | Each receives the preceding player's opening group. No group crosses two edges. |
| R04 | A and B both choose the same exposed face. The higher-priority proposal is an exact mismatch. No other player places a group. | Only that proposal gets a negative verdict. The lower-priority pair remains legal next round if otherwise eligible. The score is unchanged. |
| R05 | A and B independently attach groups to different faces of one public shard. C inspects one of these faces. | Both successful groups count once. Any new internal seam closes. C receives the frozen reading even though that face is now closed. |
| R06 | A enters standby while B sends text and C delivers a group. Another player attaches a piece in the same round. | A wakes once with all relevant updates. No second wake occurs merely from rereading them. |
| R07 | A requests any piece in 7. B has an empty bench, sees it in 8, chooses standby with a timer for 11, and all players sleep. | Empty rounds advance through 10. The request expires at the end of 10. Both endpoints wake in 11 if play remains open. B wakes once with two causes. Count three active rounds, one awake view and zero feasible gifts. |
| R08 | A withdraws in the last response round while B gives a qualifying piece and also tries to decline. | The gift completes. Exactly one fulfilled disposition reaches each endpoint. Both control attempts remain observable in the audit. |
| R09 | A requests a named shard from B while B gives that shard to A independently. | The delivery closes the new request as coincident. It contributes no evidence of a response to the request. |
| R10 | A waits until round 12, receives text in 9, wakes in 10 and chooses indefinite standby again. | The old timer for 12 is gone. Only a new qualifying cause can wake A. |
| R11 | Every player selects indefinite standby on the first turn without sending anything. | The game is quiescent after one round. There is no forced inspection, no repeated standby call and no synthetic placement. |
| R12 | A sends a request in 36, B makes a successful final snap in 36. | The solution round is 36. The request has zero response opportunities. No decision or transfer is created in 37. |
| R13 | A valid gift is accompanied by an overlong message. Another player sends a valid message with an illegal work operand. | The gift and second message both arrive. The two illegal slots have explicit independent invalid outcomes. |
| R14 | Repeat a request to B when B privately holds the requested shard and when C holds it instead. Keep all public and requester facts identical. | The requester's validation, receipt and wake behaviour agree until an actual visible response or other permitted event changes them. |
| R15 | A has no pieces and no seams. Test all channels, including silent. | Idle and standby are legal everywhere. Messages remain possible when enabled. A full-condition player can ask for work. |
| R16 | A fails a join, sends one of the two groups away, later gets it back and tries the same join in reverse. | The pair remains excluded for A. The intermediate owner did not inherit A's evidence. |
| R17 | A selects a private page while new events arrive, then immediately requests a different page ID with the same content. | The requested frozen content arrives intact. Reopening the unchanged view is rejected without losing the independent packet. |
| R18 | A and B compete for face X. A wins priority and fails. C attaches a group through face Y. That group also contains X's true partner. | Both X and Y close. Only C's group scores. A gets a negative verdict and B gets only contention. |
| R19 | A gives a three-piece group to B, sends a packet to C and submits an overlong note. | B receives three shards, C receives the packet, A retains the earlier reminder and the note failure stays private. |
| R20 | A opens round 8 with cursor 0 and inbox items 1–3. A returns a malformed envelope while a new message arrives. Interrupt the round before commit, then recover the saved reply. | The cursor stays at zero until commit, advances to three exactly once, and the new message appears as new in round 9. A retains the prior reminder. |
| R21 | In separate games A measures a pair at 799 and 800. Both faces remain available. | Neither pair can be measured again by A. Only 799 excludes an exact attempt in either direction. B's evidence is unchanged. |

The decisive scheduling property is observable independence. Altering inference latency, the worker count or an unrelated player's private command cannot change what someone else saw at the opening of the same round. Later differences must be traceable to a permitted public effect, personal action, direct edge interaction or scheduled boundary.
