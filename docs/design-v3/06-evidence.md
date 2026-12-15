# 06 · Evidence, recovery and independent replay

**Version 3 design contract.** A result is a statement about an assigned network, the information that reached each player, the decisions those players submitted and the resulting puzzle state at a specified round. A score file alone cannot substantiate that statement. The unit of audit is a complete matched block, down to each attempted model exchange.

This chapter defines the proposed records and acceptance tests. No experiment is reported here.

## 1. What a reviewer can establish

| Question | Evidence required |
|---|---|
| Were conditions assigned as planned? | A frozen study plan, independently regenerated assignments and a complete list of scheduled games, including unstarted and interrupted games. |
| Did a player have a real opportunity to help? | The exact view, legal choices, displayed order, instructions and decision request at that boundary. The observer can separately evaluate physical feasibility using sealed ground truth. |
| Did parallel work remain independent of serving order? | All views derived from the same pre-round state, a sealed set of responses before arbitration and identical transitions under permuted response arrival. |
| Was a useful action actually selected and executed? | A submitted response, its parsed choices, validity, any conflict, its committed effect and the receipts visible to each affected player. |
| Did an apparent topology effect coincide with degraded inference? | Per-arm context pressure, invalid replies, traffic volume, service attempts, missing telemetry, interruptions and latency distributions. |
| Can another machine reproduce the score? | A cold verifier that reconstructs the trajectory from the frozen initial state and original model returns, followed by a separate reconstruction of the analysis table. |

Keep three claims separate. **Replay** holds the submitted model returns fixed. **Repeatability** asks a model to decide again and measures disagreement, even at identical settings. **Replication** collects independent blocks under a declared protocol. A successful replay does not establish model determinism or generalisation.

## 2. Identity and the frozen plan

Allocate a study identifier before any outcome is observed. Freeze the design, generation rules, analysis plan, eligibility gates and the complete assignment register for each phase before opening that phase. **Confirmation is fixed at 96 independent blocks.** The pilot may determine whether to launch. It cannot resize the study or contribute games to confirmation. A failed gate stops this version. A revised design requires a new version and fresh qualifying evidence.

After all gates pass, record the pilot evidence digest, blinded gate report, decision to proceed and unchanged design digest. Then commit the fresh confirmation randomness, generate and validate its complete assignments, and seal a dated confirmation lock containing those references and the 96-block register before launching the first confirmation game. A new lock references its predecessor. Preserve every predecessor. Never include results or a file's own checksum in the material it authenticates.

The numerical defaults below apply to pilot and confirmation blocks. Each has nine assigned games, 14 actors, 45 pieces including 3 anchors and 42 loose pieces, and a horizon H of 36 rounds per game. Calibration, qualification and test manifests bind their own actor count, anchor and loose-piece counts, horizon and assignment list. For each such phase, validate the record bounds, opportunities and totals against that phase's frozen manifest. A small diagnostic can therefore pass its own checks without ever qualifying as a complete study block.

### Identity hierarchy

| Object | Stable key | Important distinction |
|---|---|---|
| Study version | Study identifier and signed-off plan digest | A changed game rule, player guide, inference setting or primary analysis creates a new version. |
| Phase and block | Study version, phase, block ordinal | Keep development, qualification, pilot, confirmation and replication separate. An ordinal has meaning only inside its phase. |
| Fixture | Generator version, input asset digest, accepted generation draw and digests of the public and sealed geometry | A selected fracture number, a game's execution order and a strategy notebook page are different quantities. |
| Game | Phase and block key plus condition key | The condition is family, degree and arm. The single silent condition has absent family and degree. Execution order is a separate attribute. |
| State boundary | Game key and completed round, 0 through 36 | Boundary 0 records the frozen deal. The first decisions reference boundary 0. |
| Opportunity | Game key, decision round 1 through 36, actor 0 through 13 | Sleeping players retain an opportunity record with a reason. |
| Logical decision | Awake opportunity key | A transport retry reuses the logical decision and payload. |
| Transport attempt | Logical decision key and attempt ordinal starting at 1 | Different actors with identical request bytes still have separate logical decisions. |
| Effect or delivery | Game key, round, phase and deterministic ordinal within phase | Preserve the originating decision and any related request, resource and recipient keys. |

Use typed fields throughout. Paths, timestamps, process IDs, model-generated text and database row numbers cannot substitute for semantic keys. Keep stable opaque player-facing labels distinct from internal identities. Do not insert treatment labels, private digests, experiment keys or future assignments into a prompt.

### Required manifests

| Manifest | Frozen contents |
|---|---|
| Study | Protocol and schema versions, code revision and source digest inventory, dependency lock, asset licences and digests, root randomness commitment, phase boundaries, graph distributions, assignment and exclusion rules, endpoints, clock rules, analysis version, decision limits, retry rules and a digest of every guide, template and vocabulary. |
| Controller | Policy identity, model file digest and quantisation, tokenizer and chat template, adapter and server versions, context limit and output allowance, structured decoding configuration, sampling settings, seed mapping, cache policy and allowed service concurrency. A mutable model alias is insufficient. |
| Block | Fixture reference, eligibility checks and generation attempts, initial ownership, geometry, opaque labels, seats if rendered, noise and arbitration commitments, shared draws, four realised edge lists and graph metrics, nine assigned games, their execution permutation and controller references. |
| Game | Exact block and condition references, instantiated protocol parameters, initial state digest, player prompt resources, eligibility evidence and expected observation masks. Each player guide is retrievable by game and actor plus content digest. |
| Execution session | Study lock, controller digest, actual hardware, host and runtime versions, effective model residence and concurrency, timing origin, connection policy, worker configuration, restart reason, previous session and last durable boundary. |

The four graphs cross lattice and random regular families with degrees 4 and 6. Each graph supplies one messages game and one full game. Silent appears once. Validate every edge list, degree sequence, connectivity and assigned pairing. At 14 vertices the degree-4 graph has 28 edges and the degree-6 graph has 42. Preserve all generation failures and rejection reasons required by the sampling rule. A preflight rejection follows the frozen generator procedure. A failure after play begins never earns a fresh fracture.

Use the study's HMAC-SHA256 draw namespaces. Store the derivation version, typed address and counter for every stochastic operation or a deterministic range from which they regenerate. A player sleeping in one game must leave all other actors' draws unchanged. A retry reuses the original seed. The independent checker regenerates the shared draws and verifies the intended differences. A manifest listing identical seeds cannot establish that those seeds were actually applied.

### Byte identity and integrity

Use RFC 8785 canonical JSON in UTF-8 for structured commitments and SHA-256 for content digests. Give each committed structure a domain and schema version. Reject duplicate keys, non-finite numbers and ambiguous type coercions. Use bounded integers for counts and wire units, canonical decimal strings for quantities outside the interoperable integer range, and the world contract's specified precision for observations. Record binary geometry with its format, data type, endianness and dimensions. Hash the retained artifact bytes and separately commit the canonical geometric values when a container can embed variable metadata.

Preserve raw inference request bodies, response bodies and ordered prompt content byte for byte. A sorted JSON digest alone erases object ordering that may matter to an inference engine. Record content type, effective decoding schema and all behaviour-relevant options. Exclude credentials, authentication headers and unrelated host data. Keep an independent digest of the actor-visible content, with display arrays and field order intact. A change in first face or first schema branch must be detectable even when the set of legal commands is unchanged.

## 3. Evidence boundaries

1. **Actor view.** The serving adapter receives only the frozen player request. It has no file or network capability for the simulator, answer key, other prompts or running results. Clear conversation state between logical calls and between games. Any cache reuse must preserve the exact input and have no cross-player conversational state.
2. **Restricted research archive.** Store actor requests, raw replies, observations, inbox deliveries, private plans if enabled for a separate experiment, full material histories, graph assignments and operator telemetry. Treat peer messages as inert data. Grant read access to authorised reviewers after the appropriate lock. Player-private during a game and releasable to researchers afterwards are separate permissions.
3. **Sealed oracle archive.** Keep hidden mating pairs, true poses, unobserved measurements, unreleased randomness and any artifact that reconstructs them outside the player and viewer interfaces. The transition engine submits adjudication queries through the world contract. Store an audit record of each permitted query. A viewer cannot use this channel to decorate live hints.
4. **Release.** Publish the protocol, plan commitments, realised treatment metadata, eligibility report, score table, uncertainty calculations, deviations and a file index. Release detailed transcripts and held-out geometry only under the study's access policy. If an independent reviewer requires the sealed bundle, describe that dependency. A redacted release can verify its published aggregates, with full physical verification reserved for access to the necessary evidence.

Build each release from an allowlist. Resolve content references inside the approved archive, reject path traversal and external links, and verify type, byte length and digest before parsing. A withheld artifact retains a commitment and reason for withholding. Keep study locks and final seal digests in an independently retained, dated record. A hash chain held entirely by its author cannot prove when a plan was frozen.

## 4. Authoritative records

Use a small transactional journal per game and immutable payloads addressed by digest. A study catalogue indexes manifests, game status and seals. A journal can be exported as ordered UTF-8 JSON Lines with a separate content directory. The portable export is sufficient to replay the game without the original database. A game has one logical writer. Model workers submit receipts and have no authority to mutate puzzle state.

Every record carries a schema version, its semantic key, record kind, game reference, boundary or round, payload digest, references to causes and a visibility class. Preserve two orders. The execution journal orders actual receipt, interruption and restart events. The semantic ledger orders the deterministic game phases and their actor or resource keys. Never resolve a game conflict by journal arrival order.

| Record | Required payload and validation |
|---|---|
| Initial state | Block commitment, public and sealed fixture references, anchor set, loose groups, initial owners, open faces, player evidence, initial ordering, empty queues and an empty private reminder for every actor. Exactly 3 anchors and 42 distinct loose pieces in the pilot and confirmation. |
| Round opened | Previous state and semantic chain digests, due wake events, 14 opportunity records and a digest of the frozen set of expected requests. No new state is visible until commit. |
| Opportunity | Awake or asleep, cause, previous standby subscription, next timed wake, pending inbox range and last seen public revision. An awake actor references one prepared decision. An asleep actor has no inference attempt. |
| Prepared decision | Pre-round state, actor view, rendered guide, ordered schema and raw body digests, model settings, seed address, input count, reserved output, context limit, visible message IDs, excluded counts by category, evidence pointers and display ranks. |
| Attempt | Logical decision, attempt ordinal, idempotency key, body digest, session, worker, transport milestones, dispatch certainty, response reference, finish reason, token accounting and any error classification. Every attempted send has a durable intent first. |
| Decision | First complete server result or scripted policy return, decoder revision, parsed work, packet and optional note, per-field validation, reason for each fallback, selected action and operand ranks. Record the note's byte and token counts, validation flag, update disposition and prior and resulting reminder digests. Preserve the original content on all errors. |
| Arbitration | All valid contenders, resources read and claimed, incompatibilities, shared draw addresses, resulting priority and disposition per contender. Record losing proposals before querying hidden truth. |
| Material effect | Decision key, operation, inputs, committed or rejected status, exact group membership in the frozen snapshot and after commit, ownership and face changes, adjudication reference when permitted, piece delta and generated receipts. For a give or split, record the entire member set at decision time. A conflict conveys no geometric verdict. |
| Packet and delivery | Sender, recipient, allowed edge, kind, exact payload, origin and delivery round, typed references, request identity if any, per-recipient inbox sequence and first boundary of visibility. No second hop without a new player choice. |
| Request and wake events | Origin, parties, opening round, permitted response rounds, actual response opportunities, last eligible round, disposition, linked response decision, notices to both parties with reason, subscription state, sorted set of wake causes and next eligible decision. Every termination has a specific cause. |
| Round committed | Contiguous round number, predecessor, ordered event commitment, resulting state commitment, prior and new private reminder digests by actor, attached count, request and wake summaries, pending future changes and terminal predicate results. |
| Game sealed | Last committed boundary, terminal reason, first solve round if any, end-of-horizon score inputs, opportunity and traffic totals, attempt reconciliation, session list, file inventory digest and roots of both journals. |

Record a packet outcome independently of material success. A valid message survives a losing placement conflict. An unparseable response envelope consumes the actor's decision as idle with no packet. A parseable envelope with a bad material field preserves a valid packet, and the converse preserves a valid material action. Distinguish deliberate idle, standby, invalid reply, lost arbitration, failed exact test and infrastructure interruption in every report.

Validate the optional private note under Chapter 4's text rules, including both the 64-token and 256-byte limits. A valid supplied note replaces the previous reminder at commit even when a different field fails. Empty text clears it. Omission, an invalid note, an invalid envelope or an asleep round retains the prior reminder. Record those cases separately. Keep the byte content in the restricted archive, and commit the prior and new digests even when equal. A note never wakes anyone, travels in a packet automatically or confers verified knowledge. Its only future use is within that actor's game.

For a pre-existing request, record all applicable settlement conditions as well as the winning reason. Check priority in descending order of fulfilment, withdrawal, decline, obsolescence due to public placement, expiry and terminal closure. A new request and a matching unsolicited transfer in the same round receive the `coincident_delivery` label. Exclude this pairing from response counts because the giver could not have seen the request. Preserve explicit gift references, unreferenced qualifying gifts and coincident deliveries separately.

For each request delivered at boundary s, preserve the following nested counts, with one evidence row per possible response round.

| Count | Test |
|---|---|
| Scheduled global response rounds | The next three rounds s + 1 through s + 3, clipped at H. A last-round request has zero. These scheduled positions may go unused. |
| Elapsed open rounds | Play reached and committed this round with the request still open at the start. Sleeping consumes global time. A round that ends in a solve still counts when it began open. |
| Visible awake opportunities | The recipient was awake and the request appeared in the frozen view for that round. An invalid return still consumed a visible opportunity. An awake recipient missing an active request signals a visibility defect. |
| Executable gift opportunities | At least one legal give in that visible view could satisfy the request from the recipient's then-owned groups. Count each qualifying round once. Record candidate groups separately. A delivery arriving at the end of this round cannot supply this opportunity. |

For unplayed positions preserve the reason, such as an earlier resolution or game termination. An interrupted round remains unresolved until recovery. Do not score it as ignored. A sleeping recipient contributes no visible or executable opportunity. Expiry occurs only after the third response round. If play ends sooner, settle any higher-priority effects first and record terminal closure for still-open requests. A final status can be delivered to both private histories without either player receiving another decision.

The semantic commitment for a round includes the prior commitment, all actor-visible inputs and accepted response content, interpreted decisions, arbitration, ordered effects, delivered evidence and resulting state. Exclude host timestamps, transport IDs, cache counters and worker assignments from that commitment. Bind those fields separately in the execution journal. A playback under different worker ordering can then establish semantic equivalence while retaining distinct operating records.

## 5. Commit and recovery procedure

### One simultaneous round

1. Recover the last committed boundary. Apply wake rules for the upcoming round against that boundary. Freeze the complete observation set, with all actors seeing the same public state. Validate every context budget before issuing any request in that round. A rendering or capacity defect pauses the game.
2. Write the round plan, including the expected actors and exact request digests, durably before dispatch. Record each attempt intent before handing the request to transport. Model workers may run sequentially or concurrently. No player sees another return from the same round.
3. Persist response bytes and the completed attempt receipt as soon as they arrive. Reconcile the set against the prepared requests. Preserve successful returns during interruptions. Only a complete set of unique logical decisions opens the resolution barrier.
4. Validate work, packet and private note independently inside a valid envelope. Resolve incompatible material claims, then adjudicate the permitted tests. Apply material effects together, deliver packets, settle requests, update private state, calculate wake causes and evaluate the terminal predicates in the simulator's specified order.
5. Publish effects, deliveries, new state and any terminal marker in one transaction. The observation cursor, inbox, private reminder and ownership update together. An interrupted transaction exposes the previous boundary. Immutable blobs must already be durable before a committed reference can name them.
6. Notify the observer and update disposable projections after commit. Seal the game only when every attempt intent is accounted for and the terminal boundary passes the integrity checks.

With no actor awake, materialise empty rounds as needed for expiry or timer events. A jump over empty rounds must reproduce the same boundary records. Evaluate `solved`, `horizon` and `quiescent` in that order. A quiescence certificate lists all sleepers and proves there is no actionable future change within the remaining rounds. Terminal closure records the fate of unresolved requests. It cannot grant another action or add elapsed rounds after round 36.

### Failure classification

| Observed event | Required response |
|---|---|
| The server returned a complete model response with malformed player content, a refusal or a disallowed choice | Retain the response. Apply the declared fallback and charge the opportunity. Never ask for a better answer. |
| Request definitely failed before execution | Preserve the failure. Permit an identical send with the same logical key, request bytes and seed within the retry limit. |
| Server executed the request and its durable response is recoverable by key | Retrieve that exact result. Verify the logical key and request digest. A different response under the same key is an integrity failure. |
| Timeout or crash with uncertain execution and no retained result | Pause and reconcile with the serving journal. A later send is allowed only if non-execution is proven or the backend provides durable idempotent recovery. A repeated seed alone cannot recover a lost response. |
| Input truncation, effective model mismatch, broken transport framing, missing artifact or contradictory delivery | Record a protocol or infrastructure incident. Preserve the last good state. Resume only when the original evidence and identical execution conditions can be restored. |
| Crash after all decisions were saved but before the state transaction committed | Reconstruct the previous boundary, reuse the saved decisions and repeat deterministic resolution. No new inference is required. |
| Crash after commit but before a UI update or score export | Regenerate the projections from the committed ledger. |

Permit at most two additional sends after the first attempt, including any idempotent retrieval through the decision endpoint. Record every attempt and its cost. Exhaustion pauses the game for evidence reconciliation. A backend without durable idempotency has a genuine unrecoverable case when an executed response is lost. Label this incident as an uncertain dispatch.

An interruption preserves the assignment, study identity and all available outcomes. Mark an irrecoverable game and its block incomplete. Release the incident and any descriptive evidence, retain the original denominator and withhold complete confirmatory claims. No substitution of an easier fracture, different graph, alternate model or fresh decision is allowed. A protocol repair receives a new lock and separate run history.

## 6. Cold verification

The verifier starts with read-only evidence, an empty cache and a separate output directory. It never calls a model. Use a reference implementation of the state and scoring rules independent of the production scheduler, summary writer and checkpoints. Share the published data definitions and frozen numerical specification. Document any common geometry dependency and test that component against analytic fixtures so a shared mistake is visible.

1. **Inventory.** Verify the independently retained lock, file digests, schema versions, parent commitments and required artifacts. Reject unknown semantic events, repeated keys, gaps and unexpected actor calls. Recover the exact protocol version from the manifest.
2. **Assignment.** Regenerate fixtures, initial ownership, graph labels, treatment order and random draws. Compare realised values and verify all nine assigned games, including the one silent baseline. Verify the silent player projection is invariant under graph substitution.
3. **Visibility.** Rebuild each actor's observation and permitted commands from delivered evidence. Recreate the actual prompt bytes, schema, display order and context accounting. Compare before reading the submitted choice. Flag leakage of an unrevealed peer inventory, future delivery or hidden mating fact.
4. **Returns.** Reconcile attempts with decisions, including invalid replies. Reparse original bytes. Validate each field, recompute fallback reasons and check that policy, actor, round and requested settings match. Source the selected command from the stored return and cross-check the action summary. Recount note bytes and tokens, derive the replacement, clearing or retention decision, and reconstruct both reminder digests.
5. **Transitions.** Regenerate contention sets, priorities, adjudications, transfers, packets, request state and opportunity counts, actor receipts, sleeping states and terminal predicates. Verify each actor's reminder transition against both committed digests, its appearance in the next awake view and its absence from all wake causes. Compare after every boundary. Each piece is an anchor, a loose member of exactly one owned group, or permanently attached. A piece cannot occupy two states. Every successful group placement increments progress by precisely its newly attached members.
6. **Endpoints.** Rebuild the cumulative attachment path from unique completed placements and reconcile it with state membership. Fill valid early terminal states forward to the fixed endpoint for analysis without inventing model calls. Keep interrupted observations missing. Verify all declared outcomes and break down exposure by player and condition.
7. **Analysis.** Recompute the registered comparisons and uncertainty from verified game rows. Preserve block pairing and the single silent observation. Compare report-ready rounded values only after comparing the underlying counts and unrounded quantities. Reconstruct runtime summaries from instrumented attempts separately.

Stop on the first divergence per game and emit the phase, game, boundary, actor if applicable, record kind, field path, expected and actual digests, and the smallest authorised diagnostic excerpt. Continue checking other games for the incident report. An unverifiable game cannot enter a certified result. Track material validity, ledger integrity, execution telemetry completeness and statistical eligibility separately.

## 7. Clocks, costs and scale

The scientific clock advances by one committed round. Simultaneous operations share a boundary. A slower inference host can increase operating cost but cannot consume a player's next puzzle turn. Record starts and ends of fixture generation, planning if enabled, decision collection, resolution, persistence, recovery, verification, analysis and rendering separately.

Measure intervals with one monotonic clock per session. Capture UTC timestamps for cross-session chronology, machine and session identities, monotonic units and process restart markers. Store request enqueue, dispatch, first byte, final byte and durable receipt milestones where available. Subtract only readings in the same clock domain. On restart aggregate known active intervals and record downtime separately. A remote server's duration is a separate measurement. A replay can check the recorded arithmetic while the historical readings remain telemetry.

| Report | Definition |
|---|---|
| Logical uptake | Per game, count awake decisions, sleep opportunities, deliberate idles, invalid envelopes, invalid slots, valid attempts, conflicts, successful placements and packet deliveries. Reconcile 14 opportunities for each materialised round. |
| Effective throughput | Unique completed logical decisions divided by measured active collection time, using the union of overlapping windows on one coordinator clock. Report valid commands per second as a separate numerator. Include recovery overhead in end-to-end time. |
| Service load | Calls and attempts, input and output tokens, context utilisation, cached input when available, latency median and 95th percentile, queue delay, service errors and unknown fields, separately by arm, degree and executed round. |
| Research cost | All metered attempts including failed sends that incurred inference. Separate qualification and pilot expenditure from confirmatory expenditure. Report missing token counts explicitly. Report attached pieces per 1,000 tokens only with a known positive denominator. |
| Parallelism | Report awake actors, simultaneous committed material actions, contention and deliveries to recipients acting in the same round. Measure serving concurrency separately from game concurrency. |
| Offline cost | Verification seconds per game, bytes read, peak memory, archive size, cache hit rate, and time per stage on a named hardware profile. Include both cold and warm measurements. |

A full block has at most 324 game rounds and 4,536 logical player decisions. Capacity planning should also cover up to 13,608 transport sends under the restricted retry rule. Scripted controllers can exercise the same player slots without incurring inference. A model token estimate uses measured input and output distributions for the intended arm and controller, with a separate upper bound from the frozen limits.

Keep game-local indexes on decision, attempt, actor round, delivery and request keys. Stream the game once in boundary order. Check every content digest on first read and invalidate cached entries on any identity change. Cache only validated immutable inputs, keeping actor-specific perturbations and decisions outside shared geometry caches. Recompute scores from events even when a checkpoint is available. Rebuildable indexes and score files do not participate in adjudication.

For scaling tests use the same fixed trace repeated at 1, 10 and 100 blocks with distinct test identifiers. Record bytes decoded, distinct payloads, resident memory and elapsed time. Each game's journal should be scanned once per complete audit, regardless of the number of earlier games. Recheck one isolated game without opening unrelated transcripts. Run the same trace with reordered workers and cold caches. Require identical semantic commitments. Report any speed gain together with its memory cost and the evidence that semantics survived.

## 8. Acceptance examples

| Challenge | Expected observation |
|---|---|
| Actor 2 gives a loose group to actor 7 in round 8 while actor 7 places a different group. The sender's model reply arrives last. | Both operations are adjudicated against boundary 7. Actor 7 can first use the delivered group in round 9. Reversed receipt order yields the same boundary 8. |
| An actor's only legal physical work disappears and the player chooses standby. A pending request has a future expiry inside the horizon. | The verifier rejects a premature quiescent stop. It reconstructs the expiry notice and the next eligible wake even if no messages arrive. |
| A player writes a valid note while entering standby, then returns an invalid note at the next awake decision. | The note change alone cannot wake the player. The next view contains the valid note, and the bad note leaves its digest unchanged. |
| A request arrives in round 32. The recipient is awake with an empty bench in 33, chooses standby, sleeps through 34 and wakes in 35 with an eligible group delivered at the end of 34. | The record has three scheduled and elapsed open rounds, two visible opportunities and one executable gift opportunity. Whether the recipient used it is a separate outcome. |
| A last-round request receives no response. | Its terminal disposition appears in evidence. The clock ends at 36 and no extra decision exists. |
| A stored snap targets a known failed pair that the ordered menu had already excluded. | A genuine invalid reply remains a charged invalid selection. A recorded successful placement fails replay. |
| A worker writes a valid packet and an invalid action. An export drops the packet. | Parsing recovers the valid packet. The first divergence names the lost delivery and affected inbox sequence. |
| A response from the next game has the same actor and round. | The logical key, request reference and chain predecessor expose the substitution. |
| A second result appears for an already accepted decision. | Quarantine the duplicate and reconcile service evidence. Never choose the more successful result. |
| An analyst duplicates the silent row four times, drops an invalid-response game or replaces an interrupted fixture. | The assignment register and expected key set reject the altered cohort before estimation. |
| A score changes total compute time while keeping physical progress identical. | Material replay still agrees. Reconstructing phase intervals detects the telemetry mismatch. |
| The selected fixture is number 10 and the run contains only one game. | Guide lookup uses the game and actor reference, independently of both fixture ordinal and notebook order. |

## 9. Prior archives and change control

Keep earlier protocols read-only and identify them by their original manifests and guides. An older recording that lacks an essential commitment may support a narrower historical replay. Document exactly which questions remain unverified. Never infer a missing player view from a newly written guide. A restored historical path requires a separate recovery record linking the original byte digest, proposed mapping and corroborating evidence.

An export conversion writes a new artifact with the source digest, conversion version, fields preserved, fields lost and verification result. Preserve the original archive. Historical controls and old model runs remain descriptive evidence for design choices. They cannot be pooled into the new matched cohort or stand in for newly qualified controllers.
