# 01 · Study protocol and identification

## 1. Scientific target

The population comprises independent draws of one specified vase, fracture process, private deal, agent labels, local evidence, presentation order, scheduling priorities and model seeds, with a fixed team size and controller. The model is part of the population definition. Fourteen instances of a checkpoint constitute one team. They share no state outside the simulation. Generalising to other models, human teams, other meshes, learning over games or other message capacities requires replication.

The causal intervention assigns an entire graph and a channel policy to a fresh game. Interference within a team is the mechanism being studied. Between games the simulator, controller memory, caches containing responses, requests, notebooks and inboxes reset. There is no independently randomized treatment of individual actors. No shard, turn, agent or individual graph edge is a replicate.

The main question has three parts.

1. At matched degree, what changes when the available edges are arranged as a sampled random regular graph instead of a circular lattice?
2. Within these two graph families, what changes when degree increases from four to six?
3. Does the gain from the extra two neighbours differ between graph families?

All three tests are two-sided. A network that creates more independent routes might also increase contention, redundant recommendations and the number of plausible recipients. High clustering might reinforce useful local conventions or trap evidence in a neighbourhood. These are competing explanations. The treatment changes several graph statistics together, so no answer identifies the causal contribution of clustering, centrality or shortest path length alone.

The primary scientific endpoint is the fraction of initially loose pieces correctly on the vase after 36 rounds, under full interaction. The literal probability of finishing and the number of rounds spent unsolved are prominent secondary outcomes. Partial progress remains informative if very few teams finish. A progress result alone does not justify a claim about completion probability.

## 2. One block, nine fresh games

A block is one independently generated puzzle and its matched conditions. Each game starts at boundary zero from the same three fixed anchors, labelled pieces, ownership and public descriptors. There are 14 places at the table. Give each actor three of 42 loose shards. The graph describes legal direct contact and exchange. Seating is independently assigned. No physical distance affects an outcome.

| Condition key | Graph | Degree | Edges | Density | Text | Transfer and requests |
|---|---|---:|---:|---:|---|---|
| S | none visible | — | 0 | — | no | no |
| L4M | lattice | 4 | 28 | 4/13 | yes | no |
| R4M | random regular | 4 | 28 | 4/13 | yes | no |
| L6M | lattice | 6 | 42 | 6/13 | yes | no |
| R6M | random regular | 6 | 42 | 6/13 | yes | no |
| L4F | lattice | 4 | 28 | 4/13 | yes | yes |
| R4F | random regular | 4 | 28 | 4/13 | yes | yes |
| L6F | lattice | 6 | 42 | 6/13 | yes | yes |
| R6F | random regular | 6 | 42 | 6/13 | yes | yes |

A graph in M is byte-identical to its counterpart in F. The S game has no graph label, no neighbour identities or slots, no hidden edge-dependent arbitration and no network traffic. S has a public vase, observes public progress and can still experience contention. It is one shared reference for all eight games. No imputation of eight silent games, duplicated silent rows or test of family differences inside S is allowed.

This is a **total opportunity effect**. The full arm includes a text channel, typed requests and the option to transfer an entire loose group. Each player can do one action and independently send one packet to one direct neighbour in a round. One transfer and one packet may have different destinations. A transfer consumes the sender's material slot. The total number of possible sends per team per round is 14 in either connected degree. A player can receive several deliveries. Incoming congestion and choice among permitted recipients can vary with the graph. A relay requires a new voluntary send in a later round. No exchange or common role assignment is mandatory.

The primary contrast holds the rules, attention budget and degree sequence fixed when changing shape. It estimates the effect of access to this network whether or not agents use every edge. M versus S includes seeing a neighbour list. F versus M is a bundle of structured negotiation and moving pieces. A study specifically isolating transfer would need an extra condition with identical negotiation and no delivery. Do not interpret edge-use correlations as randomized effects.

## 3. Construct the intervention exactly

### Lattice

Begin with a uniformly shuffled cyclic order of actors independent of deal, seating and public names. For degree four connect each position to the positions one and two steps clockwise and anticlockwise modulo 14. For degree six also connect the third neighbour in each direction. The two lattices share the cycle and are nested. The cycle is never shown to players. Actor numbers, rendering coordinates and presentation order give no intentional hint about it.

### Random regular

For each degree independently sample a **uniform labelled simple graph with that degree sequence**, conditional on connectivity and exclusion of the corresponding lattice isomorphism class. Actors are distinguishable. Isomorphic labelled graphs are permitted across blocks. Sampling unlabelled shapes uniformly would give a different distribution.

Use exact counting of labelled completions for these small graphs.

1. Start with the remaining degree of each actor set to the target. An unfinished vertex can only connect to another unfinished vertex. Edges to previously eliminated vertices have already been decided.
2. Pick a deterministic vertex of highest remaining degree, breaking ties by internal actor index. Enumerate in lexicographic order every subset of other unfinished positive-degree vertices of the required size. Connect to that subset, remove the chosen vertex and decrement each selected residual by one.
3. Count the legal completions under each subset. Negative residuals, too few vertices, odd totals and nongraphical sequences have zero completions. An all-zero residual has one. A memoized count can use the sorted residual multiset because relabelling preserves counts. When grouping equivalent residual cases retain the multiplicity of distinct labelled subsets.
4. Draw an exact uniform integer below the sum of completion counts. Choose the subset by integer cumulative weights and recurse. Each final labelled simple graph has one construction path. The product of successive count ratios telescopes to the reciprocal of the root count.
5. Reject a complete sample only if disconnected or graph-isomorphic to the lattice at the same degree. Use an exact isomorphism test, with cheap invariants as preliminary filters. Draw again under the next independent proposal address. After 1,024 failed proposals halt the generator and investigate. Never substitute an easier graph or relax eligibility.

The random degree-six graph is a fresh sample, so the random-family degree contrast changes the distribution of degree-regular networks. It does not represent the literal addition of 14 specific edges to one realized graph. A nested-edge intervention would address a different question. No filtering on mean distance, clustering, apparent visual randomness, opportunity quality, measured progress or observed treatment separation is permitted.

### Independent checks and diagnostics

For every realized treatment verify 14 vertices, no loops, no duplicate edges, symmetry, connectivity, exact degree at each vertex and the edges in the table. Check the two lattice adjacency sets against a second modular-distance construction. Check each random sample against exact isomorphism, independently of stored acceptance flags. Verify the exact sampler on small labelled sequences by exhaustive enumeration, including the 3 two-regular graphs on four labelled vertices, the 12 two-regular graphs on five and the 70 three-regular graphs on six, before any exclusions.

Record the sorted edge list and hash as authoritative. Derive density as twice edges divided by 14 × 13, local clustering averaged over vertices, transitivity, triangle count, mean shortest-path length over 91 unordered pairs, diameter, vertex connectivity and normalized Laplacian second-smallest eigenvalue. Record algorithms, conventions and tolerance for floating-point diagnostics. Publish realized distributions, including overlap. Repeated random shapes are evidence about the sampling distribution.

Also record, from sealed truth after the deal, the fraction of true loose-piece contacts initially held by the same player, the fraction spanning distinct players who happen to be neighbours and graph distances between owners. These measures explain how a graph may help. They must not be used to select graphs or adjust the primary estimate. A neighbour-rich placement of complementary shards is a possible consequence of assignment.

## 4. Randomness, order and isolation

A study custodian generates a fresh 256-bit independent secret for each phase. Commit the phase purpose, design digest and SHA-256 commitment of that secret before generation. Use separate development, scripted validation, model qualification, live pilot and confirmation secrets. Draw the confirmation secret only after the design and go/no-go decisions are frozen. Record every rejected generation attempt. Reveal the secret to independent verifiers after the corresponding data lock. Keep it away from controllers and model servers.

### Addressed draws

Each stochastic choice uses HMAC-SHA256 with the phase secret and an RFC 8785 canonical UTF-8 array of typed values. The ordered fields are protocol label, phase, block ordinal, purpose, entity tuple, proposal ordinal and draw counter. Phase-wide draws use the reserved string “phase” in place of a numeric block ordinal. This sentinel is never a block. Use protocol label “vase-network-v3.1”, ASCII purpose names, zero-based ordinals and counters, and integer round numbers from 1. Entity tuples use canonical internal identities. Never include wall times, process IDs, directory names or the number of previous calls. Store address conventions and test vectors in the release record.

Read unsigned bits in big-endian order. To draw an integer below a positive bound, take enough bits for the bound minus one and reject values outside the requested range, consuming a new counter. A bound of one returns zero. Extend beyond 256 bits with further counters. For permutations, Fisher–Yates swaps use independent bounded integers in descending index order. When a real-valued uniform draw is required, use the first 53 bits divided by 2 raised to 53. Geometry records state numerical precision and rounding. A fixed signed 31-bit-compatible model seed uses a bounded draw below 2,147,483,647. No floating-point modulo or library-global random sequence.

| Purpose namespace | Entity tuple and use | What is held fixed |
|---|---|---|
| fracture | candidate index and site index, with generator-specific coordinate keys | One accepted fixture per block |
| anchor, side, shard | canonical geometry indices and label permutations | Same anchors and opaque public identities in all games |
| descriptor | side and measurement kind | All actors observe a given descriptor consistently |
| deal | permutation of loose internal identities plus independent actor order | Deal cyclically to the permuted actors, three each |
| actor, seat, cycle | three independent permutations | Names and decorative seats shared across games, lattice cycle shared at both degrees |
| request | actor and round within a block, permuted public handle pool | Shared request handles for the same origin across conditions, irrespective of recipient or whether sent |
| regular | degree, labelled proposal, recursion depth and subset selection | Same resulting graph for M and F |
| reading | actor and sorted pair of physical sides | Rechecking or changing owner never redraws a given actor's potential measurement |
| priority | round and actor permutation | No action, target, condition or fit information in the draw |
| display | actor, round, presentation field and public option identity | Sorting keys for shared items are unchanged if another item disappears |
| model | actor and round | Common seeds, including unused opportunities when asleep |
| execution | permutation of the nine unique condition keys | Independent scheduling order within each block |
| analysis | bootstrap draw and sampled block position | Whole paired rows reused across reported contrasts |

The uniform-physical control, synthetic verification, capacity test positions and directed diagnostic sampling have distinct control, synthetic, capacity and diagnostic purpose namespaces. Subdivide each purpose by a fixed child key whenever one operation uses several draws. Collision ties for hashed presentation order use opaque identifiers. A uniform priority permutation solves resource conflict using a common relative order. It never inspects private truth. Deriving priority only after identifying the contenders would make two graphs use different tie-breaking rules. Matching model seeds reduces one source of variance. It does not imply identical responses or guarantee GPU determinism.

### Order of execution

Within each phase, prepare and validate the complete assignment register before the first policy sees a game. Randomize the sequence of blocks by an independent execution draw with a phase-level scope. Shuffle the nine games separately inside each block. Run one game at a time on one fixed service profile. Complete its nine games as a block before advancing, except for an explicit recorded infrastructure pause. No queue-priority changes based on apparent progress. Interleave model warm-up checks at the same boundaries for each block. Do not warm up on a future confirmatory position.

Use stateless requests and reset all game-specific material at each game boundary. Keep controller weights fixed and identical across actors. No previous-game strategy, solved example, private state, token cache capable of adding content, experimental labels or running score from another game enters a prompt. Reusing immutable geometry computations is allowed only under identity checks. Execution order, job length and hardware telemetry are unavailable to players.

### Contamination and concealment

Check duplicate fixture identity across phases using the canonical unlabeled physical fracture digest, independent of public labels and container metadata. Reject duplicates before assignment. Use one deterministic attempt sequence per fixture, logged and bounded as specified in Chapter 2. Once the register is sealed, retain every assigned cell. If a preparation defect is discovered after sealing, quarantine it and follow the incident policy. No redrawing after a poor outcome.

Players learn their own available commands and direct neighbour aliases. They may infer structure from interactions, a real consequence of the intervention. No global topology, degree label, private seam key or experiment hypothesis is shown. During collection the operator dashboard exposes throughput, contract violations, service health and block completion. Effect direction, per-arm performance rankings and interim confidence intervals remain sealed. A separate incident reviewer may examine a failed trace under an access record. The pilot gate report omits effect signs.

## 5. What can invalidate the comparison

| Threat | Control | Falsification check |
|---|---|---|
| Easier travel or privileged seats | Seat-independent unit cost and independent permutation | Reposition the renderer. The complete semantic trace must match. |
| Geometry, ownership or actor ability imbalance | Same fixture, deal, evidence process and policy in all games | Compare keyed initial-state projections before dispatch. |
| Lucky order for one graph | Common priorities and display keys, shuffled game order | Permute response arrival and independently recompute winners. |
| Information transfer through the shared vase | Explicit common public board and single S baseline | Account for observed placements separately from packets. |
| Context loss in high-degree games | Fixed bounded observations and preflight before inference | Replay saturated traffic at both degrees without dropping required facts. |
| Accidental coordination through shared model sessions | Fresh stateless contexts and access separation | Inject an actor-local canary and inspect all unauthorized views. |
| Inferring capability from good controls | Separate scripted, solo, dyadic and unguided model gates | Verify controller identity on every decision. |
| Counting games, agents or repeated graphs as independent | Paired block estimators | Reject an analysis table with duplicated block-condition keys. |
| Selecting only successful runs | Fixed register, no substitution and explicit incomplete outcomes | Reconcile planned, started, interrupted, replayed and scored games. |

## 6. Extensions with different estimands

The primary graph comparison covers two densities and two regular families. It cannot locate an optimum or support a universal statement about connectivity. A later shape study can hold vertex count and edge count fixed while varying hubs, modularity or degree heterogeneity. Pair a hub graph with a random graph preserving its labelled degree sequence to distinguish degree inequality from arrangement. A cycle and a complete graph each give essentially one connected regular shape at their respective extremes. They can serve as descriptive boundary cases, without pretending they form a matched factorial comparison. A later dose-response study needs at least three deliberately selected densities and new multiplicity and precision planning.

A separate longitudinal study may ask whether teams discover better conventions over different vases. Its independent unit would be an entire multi-game sequence. Carry only general lessons through a validated abstraction that removes object references. A study of dynamic rewiring, collaboration leases, local transfer distance, shared piles, broadcast, staffing or heterogeneous models must similarly specify a new intervention and collect fresh data.
