# 07 · Software design and implementation contracts

## 1. Boundary of the future system

Design a separate Python 3.13 package named **vase_study**. Use explicit protocol and schema revisions. Existing experiments remain a read-only historical lineage. At this stage no decision about reusing a previous module depends on its implementation. A future implementation review may admit a component only after it passes the V3 contract with independent fixtures. Do not change old manifests or teach a legacy replay to interpret V3 semantics by guessing.

The central design decision is that **the transition engine can run with a recorded vector of decisions and no model, database, network, renderer or wall clock**. The collector supplies those decisions. The verifier checks them. The analyzer operates only on verified exports. A GUI is a client of the collector and observer read models. It cannot maintain a second set of rules.

### Proposed runtime and dependencies

| Concern | Choice and constraint |
|---|---|
| Domain core | Immutable typed records, enumerated outcomes, integer round arithmetic and explicit state validation. No dynamic global state. |
| Mesh preparation | Isolated offline exact-construction geometry worker using a pinned CGAL exact-predicate, exact-construction kernel or a conforming equivalent. Its output is frozen and tested independently of rendering. Resolve distribution licensing before packaging a native dependency. |
| Network generation | Exact integer counting and sampling in the design layer. NetworkX for independent graph checks, exact isomorphism and descriptive metrics. |
| Precision and statistics | Integer counts and canonical units in play. Pinned NumPy and SciPy for analysis, bootstrap aggregation and distribution quantiles. |
| Serialization | Versioned JSON Schema for records, deterministic canonical commitments, explicit byte-preserving request store, lossless compressed blobs. |
| Durable storage | Local SQLite transactions per game, append-only records, study catalogue and content-addressed files. No assumption of safe shared writers on network-mounted databases. |
| Inference | Local stateless Ollama-compatible adapter with a tokenizer and template verifier. One qualified controller release per study. A scripted adapter exercises the same view and validation boundary. |
| Reports | Portable JSON Lines and CSV summary tables, static figures with accessible tables, optional local workbench. No browser required to collect, verify or analyze. |

A geometry feasibility milestone precedes the main build. Prove the normalization and exact clipping process on the actual eligible asset in development. Record precision, kernel version, deterministic export, rejection rate, peak memory and generation latency. If exact constructions are infeasible, revise the geometry specification before collecting any study evidence. Replacing an exact verdict with an approximate distance threshold would change the game.

## 2. Components and ownership

These are future package responsibilities and boundaries. The callable names describe contracts, not executable definitions.

| Unit | Public operations | Inputs and outputs | Forbidden responsibility |
|---|---|---|---|
| protocol | resolve, validate, lock | Typed draft plus release identities to immutable study plan or named violations | Silently filling scientific settings from changing defaults |
| draws | bounded, permutation, priority | Phase secret and typed address to draw and audit address | Mutable global random state |
| assets | normalize, fracture, certify | Licensed source asset and candidate draw to canonical geometry and certification report | Access to treatment or measured outcomes |
| fixture | label, deal, measure, partition | Certified geometry and independent draws to public tables, sealed oracle and starting ownership | Model calls or policy-dependent generation |
| networks | count, sample, describe, verify | Graph design and block key to immutable adjacency and diagnostics | Selecting by desired result or replaying trials |
| assignment | make_register, instantiate | Plan and validated populations to precommitted game definitions | Choosing substitutes after launch |
| world | initialize, project, check | Immutable world to public and actor-specific facts or invariant failures | Model access and effect ordering |
| evidence | remember, exclude, summarize, page | Prior personal evidence and authorized receipts to bounded new actor record | Other actors' private facts or hypothesized intent |
| options | derive, contains, explain | Local facts and visible capabilities to factored command relation and generic error codes | Access to private sibling lookup |
| guide | render, order, measure | Local view, guide release and display draws to exact model request and capacity certificate | Recommending or executing a move |
| decode | separate, validate_slots | Complete model content and local relation to accepted slots and typed invalid reasons | Resampling or looking at future effects |
| controllers | decide, identify | Prepared request to a single complete raw return or transport disposition | Arbitrary game files or hidden answer access |
| arbiter | claim, arbitrate | Snapshot, eligible work and priority permutation to admitted tests and contention | Reading fit answers before resolving collisions |
| judge | evaluate | Admitted tests and sealed fixture to one result per test | Seeing model text or ranking alternatives |
| reducer | apply, settle, wake, terminate | Snapshot, submitted choices and authorized verdicts to proposed next boundary and caused events | Storage, timers in seconds and direct model invocation |
| journal | prepare, record_attempt, commit, seal | Plans, receipts, events and checkpoints to durable records | Modifying a game outcome or correcting a command |
| coordinator | open, dispatch, resume, collect | Frozen register and service profile to sealed games and incident records | Computing treatment contrasts during collection |
| verifier | regenerate, reconcile, certify | Locked plan, sealed artifacts and recorded calls to signed-off evidence status and discrepancies | Contacting the model or trusting a summary supplied by the coordinator |
| analysis | assemble, estimate, bound, report | Verified complete or incomplete register to cohort disposition, contrasts and reports | Reading private prompts to filter poor performers |
| observer | status, replay, export | Committed authorized projections to UI and archival views | Issuing game actions from the live dashboard |

Keep inward dependencies limited to records, protocol constants, arithmetic and pure rules. Domain modules cannot import a controller, persistence driver or renderer. The application layer assembles the ports. A command-line tool and the workbench call the same application operations. Independent verification is a separate package surface, with a dependency test that prevents it importing the production arbiter, reducer or score aggregator.

### Process and access boundaries

1. **Custodian and generator.** Runs offline. Holds phase secrets, private geometry, generation records and assignment. Produces immutable blocks with opaque fixture references. Releases the material needed by each service and a separate verification bundle.
2. **Trusted game service.** Holds assigned local graph, state and validated measurement service handle. It creates projections and applies transitions. Only a narrowly scoped judge has the sibling lookup. The judge accepts an authorized actor, round, operation and pair, and returns one exact boolean or bounded reading. The scorer may derive closure from the sealed contact graph at commit. Neither interface is accessible to the controller.
3. **Model worker.** Sees a serialized request, tokenizer, model settings and transport identity. No prompt-building access to a world object. No private asset mount, service directory, secret, score table, other player's logs, external tools or persistent chat. Bind inference to the local isolated service, remove incidental credentials and disallow outbound requests except the assigned inference endpoint. An operator's model-server log is private evidence.
4. **Observer.** Consumes committed public state and redacted health events. A post-lock analyst may read authorized sealed data under a separate role. A companion UI cannot modify a committed journal. Only the incident role can open a failed live record.
5. **Independent verifier.** Receives read-only frozen assets, manifests and ledger copies. Writes a separate verification report. It does not repair the original journal. The analysis process receives a certified projection plus register commitments. A report writer can never turn a failed verification into an eligible row.

A single-machine development process may implement these roles as typed interfaces using synthetic fixtures. The live release must demonstrate effective separation of readable inputs. A naming convention or prompt instruction alone is insufficient.

## 3. Core records and units

All identifiers carry a type and parent scope. Identity equality is exact. Explicit conversions are required across scopes. An actor alias is an integer in the game roster. Shard and side handles are the bounded opaque names in Chapter 2. A board revision is a completed round. A proposal names its expected opening revision. All round numbers are integral. IDs are never compared lexically for geometric similarity.

| Record | Required fields and invariants |
|---|---|
| StudyPlan | Phase, design digest, controller release, protocol releases, N, anchors, actor count, H, degree set, family and channel set, fixed limits, draw version, planned ordinals, gate evidence references. Strictly reject unknown fields. |
| BlockDefinition | Study and block key, fixture commitments, deal and seat maps, actor names, graph keys, initial state projection hashes, common draw address ranges and nine game keys. Exactly one row per assigned game. |
| GameDefinition | Block key, arm, graph reference or absent, role-specific guide digest, controller identity, session constraints. Ending a run never edits this record. |
| FixturePublic | Available identity pools, counts, actor-authorized side descriptors and initial anchor projection. Unseen side tables remain inside the game service until a projection permits them. |
| FixtureSealed | Asset identity, contact graph, site mapping, opposite-side involution, integer sensor table, descriptor provenance, closure proof, acceptance log and solution witness. |
| Group | Nonempty set of loose shards, owner, internal adjacency, open side references and derived display alias. Canonical membership makes order irrelevant. |
| WorldState | Game, revision, fixed set, group partition, actor records, open requests, communication cursors, timed wakes, opportunity counts, first solve round and optional terminal category. Derived indexes must reconstruct from this state. |
| PlayerRecord | Alias, local evidence keyed by unordered pair, active incoming and outgoing handles, inbox cursor, bounded reminder, last visible revision, local pages, standby subscription and due causes. |
| View | Frozen authorized facts, local option relation, role text, visible order and exact cue. The audit-only wrapper adds state, schema and body digests. |
| Answer | Raw content reference, completeness, envelope assessment, work, packet, auxiliary note and independent validation statuses. At most one accepted return per logical identity. |
| Claim and verdict | Actor-round key, operation, opening group or pair, read and write keys, contender rank, admission, measurement or exact verdict. A losing claim has neither kind of verdict. |
| BatchEffect | Opening digest, complete ordered proposal and admission references, material deltas, event causes, custody changes, packet deliveries, request transitions, note changes and wake set. |
| Checkpoint | WorldState, last semantic digest, committed journal sequence, serialized schema identity and per-actor projection digests. Written only at a stable boundary. |
| GameOutcome | Actual last boundary, reason, attainment path, completed and unspent opportunities, terminal and endpoint counts, solve round or absent, integrity, completeness and telemetry flags. |
| Incident | Stable category, stage, identifiers, retry certainty, last trustworthy boundary, preserved evidence, recovery authority, resolution and expiry of any operational pause. |

Use sorted sets for canonical commitments. Preserve ordered sequences for presentations, chronology and model outputs. Visible names never embed wall time or graph identity. Assign each potentially issued request an opaque token from a keyed permutation of at least 1,024 fixed short labels over possible sender-round origins. The sender has at most one packet in a round. A unique sender-round token identifies the single possible request without exposing the number issued. A page needs only an actor-local handle tied to its original boundary. Never authorize a handle solely because it exists elsewhere in the game.
## 4. Coordinator, reducer and replay

### Study lifecycle

| State | Entry condition | Permitted transition |
|---|---|---|
| Draft | No executable assignment or model access | Validate development inputs and produce a reviewed release candidate |
| Ready | Domain and replay suites pass, exact model identity verified | Lock a qualification register with disjoint fixtures |
| Qualified | All qualification gates pass, including the two-agent diagnostic | Lock the 12-block pilot and its independent order |
| Pilot sealed | Every pilot outcome replayed and operational measurements frozen | Compute the predeclared gate report once |
| Confirmation locked | Gate report passes, version signed off and independent register of 96 blocks committed | Start assigned games without further policy selection |
| Collecting | One authoritative session owns the next unsealed game | Commit a round, seal a game, or pause with an incident |
| Paused | Last durable boundary identified, outstanding sends reconciled or explicitly uncertain | Resume exactly under the original lock, or close incomplete |
| Sealed | Every scheduled identity accounted for, raw evidence immutable | Independent verification and complete or bounded analysis |
| Released | Cohort-flow, report and hashes published together | Read-only replay or a new, separately identified study |

Every phase has its own recording and sealing cycle. A failure of qualification or the pilot creates a citable negative evaluation. It cannot be reclassified as a passing study. A paused session may preserve evidence after a failed service attempt without changing the game horizon. A cancelled, permanently incomplete study is also sealed for disposition reporting.

### One round in the future implementation

The coordinator takes the game lock, loads the last committed boundary, verifies the session and model identities, and determines awake actors from due events. Freeze once. Produce one immutable public projection and derive private views independently. Resolve all option relations and enforce the common context envelope before dispatching even the first request. Persist the prepared set.

Workers return only response receipts. Queue order is operational. After the complete return set is durable, decode each result against its exact opening view. Transform invalid slots to explicit non-effects with their original statuses. Merge the validated commands with the round's frozen priority. Arbitration emits test authorizations. Hash the authorization set before invoking the judge so a verifier can detect retrospective selection of winners.

The pure reducer takes the snapshot, validated choices, admitted tests and verdicts. It computes the union of successful snaps, new owned components after joins and splits, and transfers using original group memberships. Derive all open faces once from the resulting partition. Settle packets against opening eligibility and committed transfers. Add receipts, note changes, exclusions and cursor changes. Determine wake causes and terminal predicates. Reject a state if conservation, closure, cause or opportunity invariants fail. Return a proposed transaction. Publish after storage acknowledgement only.

Empty rounds consume no model time but still advance request clocks and timers. An all-sleeping team may end only with a proof that no future update is due. A terminal game advances no further world state. Analysis carries forward progress. It never invents additional turns.

### Two independent ways of finding errors

* The **production engine** uses incremental indexes. Examples include an open-face bit set by group, an inverse shard-to-owner map, a face-to-group lookup, an expiry calendar by boundary and an incident request index per actor. Validate each index against its source partition at every development commit. At this scale a 36-entry calendar is sufficient.
* The **reference verifier** rebuilds the partition, closed sides, capabilities, priority winners, actor evidence, message history, statuses and outcomes from the raw fixture and return vector by direct enumeration. It uses its own relation tests, count-based score reconstruction and event ordering. It may share immutable schemas, standards-conforming codecs, tokenizer binaries and locked input bytes. It must never call the production state transition to prove that transition correct.
* The **independent analysis check** reconstructs the 96 paired rows from unique newly attached IDs and a separately tabulated design matrix. Compare with the main scorer and contrast implementation before publishing. Exact equality is required for counts, identities and integer moments. Publish the tolerance for derived floating statistics.

A stored view digest comparing equal to itself is insufficient. Recreate the permitted facts and validate the actual bytes delivered to the model against those facts. Test both decision replay on a different worker schedule and model resampling on frozen inputs, reported as different operations.

## 5. Operating surfaces

The future command-line and workbench operations below are specifications. They do not exist merely because they are listed here.

| Operation | User supplies | Successful output and refusal conditions |
|---|---|---|
| Validate | Design version, asset, controller or offline profile, target storage | Readiness report with explicit missing capabilities. Never launches inference. |
| Prepare | Signed phase plan and secret reference | Frozen fixture, graph and assignment inventory. Refuses changed dependencies, duplicates and partial overwrite. |
| Inspect a position | Authorized actor view, guide identity, display variant | Exact text, menu, domain counts and context measurement. A shadow variant has no effect on a study. |
| Exercise | Development fixtures and named control | Offline trace, invariant report and performance profile. Development labels are permanent. |
| Qualify | Locked controller and qualification register | Prompt, solo, dyadic and repeatability reports, with a disposition per criterion |
| Pilot | Passing qualification digest | Twelve matched blocks, independent replay and masked feasibility decision |
| Lock confirmation | Passing gate evidence and exact release | Signed 96-block register and execution order. No live inference until this lock exists. |
| Collect or resume | Locked phase inventory and session identity | Game seals and cohort-flow state, or typed pause with evidence preserved |
| Verify | Read-only archive, trusted release commitment and authorized asset references | Per-check results, mismatch locations and certification status. No model endpoint required. |
| Analyze | Verification report and exact locked analysis | Complete report or explicit incomplete-outcome bounds. Refuses retroactive primary outcome changes. |
| Export | Authorized evidence tier and sealed selection | New read-only bundle, digest inventory and disclosure manifest. Refuses private assets in a public tier. |

**Workbench.** Keep development and locked-study controls visibly separate. A development operator can try graph families, inspect public states or preview a synthetic case. Always display the effective controller name, model digest prefix, action vocabulary, actual degree sequence, density and run designation. Mark scripted controls clearly. A locked study has no editable graph, seed, score, strategy, token, temperature or horizon controls. Provide pause-at-boundary, exact resume and a health panel. Do not offer a manual “next player” action or a button to retry unsatisfactory model replies.

The post-lock replay view has a round scrubber with simultaneous player lanes, the public vase, ownership change arrows, distinct packet and transfer markers, request state and optional actor-authorized observation detail. Display an action at its choice boundary and its consequence at its commit boundary. Annotate unavailable faces, conflict, invalid command, packet arrival and wake reasons separately. A camera path is illustrative, with no timestamps feeding back into play. The network and physical layout must be separately switchable.

### Backpressure, interruption and concurrency

Use one writer per game and one prepared round in flight. Limit the worker pool to the qualified service capacity. At most 14 logical requests can be unresolved at one opening. Each worker must complete or preserve an evidence-backed failure. A blocked persistence sink prevents further dispatch. A model timeout never silently becomes an idle. An operator pause finishes durable receipts for in-flight work before suspending. An abrupt kill follows the reconciliation procedure in Chapter 6.

A process lease is advisory. Enforce exclusive commit using a transaction checking the expected predecessor digest and a unique game-boundary key. Duplicate attempt receipts are reconciled by content, identity and transport status. An orphaned blob is retained for incident review. No garbage collection while any release or journal can reference it.

### Computational limits

The main puzzle caps sides at 360, undirected contacts at 180 and the team at 14. With N loose sides in a local view, the candidate pair space can be quadratic. Store per-source eligible-target bit sets or factored predicates. Materialize only permitted public tables and compact evidence in prompts. Keep exact counts for audit. Precompute the 64,620 or fewer pairwise central measurements once per fixture and store actor noise separately. Even a full 14 × 64,620 table of unsigned two-byte readings would take under 1.9 MB before metadata. Never share an actor's noisy reading through a cache entry lacking its actor key.

At 36 rounds, simple complete recomputation of active groups is cheap enough to prefer over fragile incremental shortcuts until profiling shows otherwise. Bound the working set by one active block, one committed game state and one prepared round. Stream older evidence. Index historical data by phase, game and actor-round. Independent replay is linear in recorded boundaries plus the cost of per-state checks. Eliminate a scan of the entire study per game. Preserve immutable order-sensitive request bytes even under compression.

## 6. Delivery order and compatibility

| Milestone | First deliverable | Required exit |
|---|---|---|
| A. Specification lock | Reviewable chapters, vocabulary, arithmetic examples, data-access map | No unresolved rule or interpretation affecting outcomes |
| B. Truth and fixtures | Tiny manual graphs, calibrated mesh pipeline, degree sampler, sealed identities | Independent geometry checks, draw vectors, exact graph counts and constructive solves |
| C. Reference dynamics | Enumerating reducer with no model, service, GUI or file dependency | Chapter 3 acceptance cases and exhaustive small-state invariants |
| D. Production dynamics | Factored menus, event ledger, storage and fault-tolerant coordinator | Independent differential replay through crash and permutation tests |
| E. Actor interface | Guide compiler, tokenizer, bounded view, scripted controllers and isolation | No unauthorized disclosure or menu mismatch, including adversarial fixtures |
| F. Model adapter | Frozen service profile, health checks and durable attempts | Validated token counts, qualification and throughput measurements |
| G. Study products | Assignment lock, cohort audit, analysis tables and reports | Synthetic recovery of known effects, multiplicity checks and missingness bounds |
| H. Collection | External pilot and conditional confirmation | Sealed evidence, independent verification and release report |

Milestones B through G are future engineering work. Use offline test doubles up to milestone E. The statistical implementation in G can be developed independently from synthetic exported tables once the record contracts are frozen. Complete it before the live pilot. Compare any prospective legacy asset or computation adapter to independently specified expectations. If an adapter differs, isolate it under the historical version or amend the design explicitly. No historical data migration may contaminate the new experimental population.

A change to a schema that affects player-visible bytes, eligibility, decisions, controller behaviour, game timing, analysis or the population triggers a new protocol release. A change confined to documentation or offline display requires a recorded review of that narrow scope and unchanged replay evidence. Maintain a compatibility matrix for readers and record versions. A reader encountering an unknown scientific revision must report the unsupported revision and stop.
