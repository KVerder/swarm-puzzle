# 02 · The vase, the evidence and the hidden answer

**Design status.** This chapter specifies the V3 puzzle. The rules here apply to every network condition, including the blinded silent control. A block has one physical puzzle, one deal and one set of noisy measurements. Replaying the block under another communication graph changes none of them.

## 2.1 What a solve means

The team reconstructs a particular fractured three-dimensional vase. Each piece has a finite set of fracture faces. Each face has exactly one true counterpart. Players have imperfect clues and can submit exact tests. A correct test establishes the relative pose automatically. The simulator enforces the original fracture geometry and supplies the alignment skill. Agents choose the pieces, tests, assemblies, allocations and communications.

This measures distributed search and coordination with irreversible correct placements. Fine motor skill, collision-free insertion, visual pose recovery, gravity, glue strength and the cost of moving a robot through space are outside the experiment. A renderer may show those motions schematically. Its camera, speed, seats and path planner must have no effect on action legality, duration or score. A physically constrained version would need a separate protocol and new controls.

Keep two graphs distinct throughout the design.

| Object | Vertices and edges | Visibility | Role |
|---|---|---|---|
| Fracture contact graph | Each shard is a vertex. Each positive-area interface between two shards is one undirected edge. | Private before discovery. A player can see connections within its own group. | Defines the hidden answer and the frontier of possible placements. |
| Agent network | Each player is a vertex. Each social edge permits interaction under the assigned channel. | Local visibility under the assigned condition. | Defines who can communicate and, when enabled, transfer a group. |

Every player can work on the public vase, irrespective of the social graph. Seeing a new attachment on the shared vase is a form of indirect coordination even in silence. The study measures the incremental value of the specified links in this shared environment.

| Use | Total pieces | Fixed anchors | Initially loose | Players | Initial loose pieces per player |
|---|---:|---:|---:|---:|---:|
| Main block | 45 | 3 | 42 | 14 | 3 |
| Solo calibration | 10 | 3 | 7 | 1 | 7 |
| Two-player calibration | 9 | 3 | 6 | 2 | 3 |

Small hand-built fixtures may replace geometry with a declared contact table for tests of the state machine. They must carry a test-only designation that the study runner refuses. All live study and calibration fractures derive from the frozen vase asset.

## 2.2 Freeze the physical asset

1. The designated object is James Ray Cock’s [Antique Ceramic Vase 01](https://polyhaven.com/a/antique_ceramic_vase_01) from Poly Haven, CC0, using the project’s original GLB as the candidate asset. Confirm the exact bytes, provenance and licence at the asset gate. Select the ceramic material volume of this single vase. Archive the original file, origin, licence, selected mesh or primitives, node transforms, units, up axis, front direction and content digest. Exclude stands, lights and decorative meshes that are not part of the solid.
2. Apply the recorded transforms in a right-handed frame with the vertical direction along positive z. Scale uniformly to 300 mm total height. Put the lowest point at z = 0 and the horizontal centre of the bounding box at the origin. Preserve the hollow interior. The mouth of the vase remains open to air. Inner wall, outer wall, rim and base enclose the ceramic.
3. Snap vertices once to a 0.001 mm Cartesian grid with ties to even. Weld identical positions across visual seams. Preserve outward winding, including the faces bordering air inside the vessel. Canonically order vertices by coordinates and oriented triangles by their cyclically rotated vertex triples, starting at the smallest vertex in each triple. Store the normalized mesh digest separately from the original asset digest.
4. Require finite coordinates, positive signed volume, one connected solid, a closed orientable boundary, manifold vertex links, exactly two oppositely directed uses of each boundary edge and no degenerate triangle, duplicate surface or non-adjacent self-intersection. Count incidences on the welded geometry. A discontinuity in UVs has no mechanical meaning.
5. If validation fails, stop before sampling any blocks. Repairing the asset requires a separately documented preprocessing decision and a new asset digest. Never heal a different copy for each fracture. Freeze the geometry kernel, its numeric settings and the validated normalized input together.

This asset defines a population of fractures of **one object**. Generalization to another vase or ceramic form requires blocking by object as an additional design factor.

## 2.3 Sample and validate a fracture

### Random inputs

Use the study's domain-separated HMAC-SHA256 draws. Specify the asset digest, generator revision, study partition, block identity and candidate number in the fracture namespace. Candidate numbering begins at zero. Distinct domains cover seed coordinates, anchor tie breaks, ID permutations, face measurements, fit readings and the deal. Sampling a bounded integer uses rejection of the incomplete final interval of the uniform bit range. A rejected draw increments only its local retry index. Worker order, file names, graph, treatment, actor call count and elapsed time are absent from all geometry keys.

### Geometry procedure

1. Sample triples of integer grid coordinates uniformly inside the normalized bounding box. Accept a proposed site only inside the ceramic, at least two grid units from its boundary and at least `0.15 × height / √N` from every earlier site, where N is the required number of pieces. Boundary points are outside for this test. Use ordered sampling until there are N sites or 262,144 proposals have been considered for this candidate. The latter limit with fewer than N sites is a logged rejection.
2. Assign each material point to its closest site in Euclidean distance. Intersect the solid with each ordinary three-dimensional Voronoi cell. For sites p and q, their common cutting plane obeys `2(q − p) · x = |q|² − |p|²`. Keep the side containing p for p's cell. Use exact plane-side decisions and shared constructions at intersections. Exact rational predicates on the integer source grid suffice for bisectors. Avoid a free tolerance that allows both pieces to own a thin sliver. Lower-dimensional shared boundaries have zero volume.
3. Keep every positive-area patch on a bisector shared by a pair of material cells. Opposite sides use the same canonical region and opposite outward normals. A thin wall can produce several disconnected patches on one bisector. Their union is **one interface**, with one selectable face on each piece. Regions may contain holes. Edges or points alone give no contact. Original ceramic surface triangles never become candidate fracture faces.
4. Assign private site identities by accepted proposal order. A private interface key contains the two site identities in ascending order. A side key additionally records its incident site. The private answer mirrors each side to its unique opposite side. Expose none of these keys or their order.
5. Check each piece has strictly positive volume, is a single connected solid, contains its site and has valid closed oriented boundary geometry. Two disconnected solids under the same site are a rejection. Cutting them into extra shards would change the prescribed workload.
6. Verify the cell interiors are disjoint and their union equals the original ceramic volume. Prove containment and disjoint interiors from the clipping half-spaces and check the partition by exact signed volumes on the construction mesh. For an exported floating-point rendering mesh also check relative total volume error at most `10⁻⁶`. Failure in an optional renderer cannot remove a scientifically valid puzzle.
7. Confirm each positive-area interface has identical planar regions on its two sides, with reversed normals. Compare regions as sets using symmetric difference area, independently of triangulation. Require an involutive, fixed-point-free sibling map, exactly two sides per interface, no self-contacts and a connected contact graph. Require positive finite area, perimeter and second central moment on every interface.
8. Limit the number of undirected interfaces to **4N**. The bounds for the main, solo and two-player settings are 180, 40 and 36 interfaces, hence at most 360, 80 and 72 selectable side IDs in the entire puzzle. A placed-to-loose interface exposes one vase face. An interface inside a bench assembly exposes no open faces. The cap is part of the target distribution and must appear in the study description.

### Acceptance policy

Use the first eligible candidate in a precommitted stream, with at most 256 candidates per requested fracture. Log the candidate index, proposal count, counts and volumes, reasons for rejection and the accepted geometry digest. Distinguish a reproducible geometric rejection from a software crash, lack of memory or numeric indeterminacy. The latter suspend generation for investigation. Never count them as a bad seed and advance silently.

The candidate check cannot use a controller, a model, an observed choice, the prospective treatment, the usefulness of a link or a desired solution time. Duplicate normalized fractures across study partitions are ineligible. Compare the asset and sorted, unlabelled site set and separately check the canonical geometry digest. Reassigning IDs cannot create a new fracture. Resolve duplicates in a fixed partition and block order before any study inference. If any stream runs out, stop the release, publish the failure and revisit the generator on development assets. A changed sampler requires a new design version.

Before freezing the generator, tabulate acceptance by setting, rejection reasons, numbers of sites, contacts and faces, quantiles of shard volume, graph diameter, contact degrees and minimum feature sizes. Examine a fixed development sample of cross-sections at base, wall and mouth. Record any bias toward simpler fractures introduced by the connected-cell and face-count constraints. Report the same statistics on the frozen set without altering its composition.

## 2.4 Anchor, label and deal once per block

**Anchors.** Sort pieces by the vertical coordinate of their volume centroids, breaking ties with a private keyed permutation. Split the list after positions `floor(N / 3)` and `floor(2N / 3)`, counted from one. Choose one piece from each band. Among all triples maximize the smallest squared centroid distance, then the sum of the three squared distances. Resolve remaining ties by a keyed ordering of the candidate triples. This distributes fixed reference points in the geometry without consulting the network or manipulating who gets a useful piece.

Place all three anchors at their true poses in a common rigid frame. A virtual jig supports them even if they are disconnected. Close interfaces between anchors immediately. All other surfaces of an anchor that meet a loose piece remain available. Anchors cannot be removed, given away, split, scored again or used as privately held pieces.

**Public identities.** Draw separate private permutations of the fixed pools S00 through S44 for shards and F000 through F359 for sides, allocating without replacement. Use these pool sizes even for the smaller calibration settings. No arithmetic relation may encode sibling identities, owning agent, shape, orientation, anchor status or surface order. IDs remain stable across transfers and the matched games of a block. A fresh fracture gets a fresh mapping. Presentation order is a separate draw. Never sort selectable rows by hidden site number, contact order, true partner or a geometric answer key.

**Deal.** Independently permute the non-anchors and the person labels using the block's deal draws. Deal the shuffled loose sequence cyclically to the permuted actors, one piece at a time. All loose pieces start in singleton groups. A player identifier ranges from 0 through 13 for a main game. Initial ownership, cosmetic seats, label mappings, descriptor errors and the actor-specific fit table are shared across matched conditions. Graph randomization uses a separate domain. No relabelling of agents to seats is allowed to recompute their measurement noise.

Each bench has logical capacity for the entire loose inventory, including all simultaneous arrivals. Preflight a complete fan-in to one recipient. For a drawing with limited space, page the bench or change the camera. The simulation must never reject an incoming group because there is no free pixel, slot or collision-free visual pose. Seat and courier distance have no charge in this experiment.

## 2.5 Information supplied to players

| Information | Recipient and timing | Deliberately withheld |
|---|---|---|
| Fixed and attached shard IDs, open vase sides and the team's attachment count | Everyone at the next round boundary | Names of hidden counterparts, owners of unplaced neighbours, future frontier, private placement tests |
| Held shard IDs, group membership, open sides and adjacency within an assembled group | Current holder | Other benches, previous owners, chain of custody, private decisions of the giver |
| Side descriptors | Anyone currently authorized to see the side | Vertices, pose, plane equation, normal, site number, unperturbed measurements, mesh order, texture coordinates and hidden shape statistics |
| Inspection reading, failed exact test or conflict receipt | The acting player | An automatic report to other agents |
| Delivery receipt and newly available inventory | Sender learns that the named group was delivered. Receiver sees the incoming group. | Remaining sender inventory, predictions, earlier private evidence and any global transfer list |

Explicit communications can convey claims about a private observation. A forwarded claim never becomes a simulator-certified measurement in a recipient's record. A receiving player may inspect independently. Players retain their own previously acquired evidence if a group leaves and later returns. No new fracture inherits evidence from these tables.

### Descriptor and inspection model

For each hidden interface region, compute area A in mm², perimeter P in mm, and its area-weighted planar covariance C. Sum over the union of all patches, include hole boundaries in P, exclude triangulation diagonals, and use the common area centroid for C. The dimensionless concentration statistic `Q = 4 det(C) / trace(C)²` lies in (0, 1]. It is invariant under rigid transformations and reflection. Opposite faces share exactly the same A, P and Q. Keep Q private. Compute these quantities once, record the numeric method and precision in the fixture, and canonicalize the resulting integer observation tables for replay.

For **each side separately** draw two independent uniform integers from −80 through +80. Multiply A and P by their respective factors `1 + error / 1000`. Round each estimate to the nearest integer, ties to even, with a minimum of 1. A visible row contains a side ID, shard ID, estimated area and estimated perimeter. The ±8% describes multiplicative noise before rounding. These are instrument readings, so the two displayed numbers need not satisfy geometric inequalities exactly. Looking at the same face again, including after a handoff, produces identical numbers.

An inspection measures similarity of two distinct open faces a and b. Use private geometric values for this instrument. For a positive descriptor X define its symmetric discrepancy as `d(X) = 2 × abs(X_a − X_b) / (X_a + X_b)`. Use the following terms.

| Quantity | Specification |
|---|---|
| Squared discrepancy D² | `(d(A) / 0.30)² + (d(P) / 0.20)² + ((Q_a − Q_b) / 0.25)²` |
| Central reading | `round-to-even(100 + 800 / (1 + D²))` |
| Individual error | Uniform integer from −100 through +100, keyed by block, actor and unordered private side pair |
| Displayed reading | Central reading plus individual error, in the inclusive range 0 through 1000 |

The similarity calculation never branches on the hidden sibling flag. Evaluate the shared A, P and Q once per interface and reuse them on both sides. Determine rounding with sufficient interval precision to select one integer. A true tie uses the even result. Unresolvable numeric ambiguity is an implementation failure. Keep a digest of the integer central-reading table. At 360 faces there are at most 64,620 unordered pairs. This is feasible to validate offline and share across games as hidden immutable data. Actor errors may be derived on demand from their keys.

**Tell the player what the scale permits.** True partners have D² = 0, so their reading is always between 800 and 1000 inclusive. A reading below 800 rules a pair out for the observing actor. A reading of 800 or above can still describe a lookalike. Reversing the pair, waiting, transferring and receiving it back do not give the same actor a new draw. The world reports direct evidence separately from messages. Preserve the distinction between an instrument exclusion and an exact failed attempt in the action record.

These constants define a controlled sensor model. Human perception has not been calibrated against them. On development fractures, publish distributions for true pairs and wrong pairs, the fraction of wrong pairs scoring at least 800 and the same fraction among the closest displayed candidates. Check identical areas with different perimeters, mirrored patches, repeated shapes and scores right at the threshold. If the instrument makes the task trivial or unusable, record a new calibration revision and requalify before freezing the study. Never tune error scales from contrasts between experimental arms.

## 2.6 Hidden state and transitions

At the end of round r, let V be the set of pieces fixed to the vase and let the remaining pieces be partitioned into nonempty bench groups. Each group has exactly one holder. The public name of a group, when needed for display, is the lowest public member shard ID. It can change after a join or split. The authoritative identity of a command operand is the shard or face named in the frozen observation and its membership at that boundary. Never resolve a stale command using a later group with the same display name.

**Closure invariant.** A true interface is closed if and only if both incident shards are in V or both are in the same bench group. An interface between distinct loose groups remains open even when both groups have the same owner. Ownership, adjacency on screen and an incoming delivery cannot cause a join. A bench group must be connected in the subgraph of true contacts induced by its members. A newly received singleton stays a singleton until explicitly joined or placed.

The following table defines the physical admissibility and effects of one accepted command on a frozen state. The scheduler applies the actor's evidence rules and resolves contention before an exact test can produce a verdict. The complete command vocabulary also includes the non-material choices described in the player and round specifications.

| Command | Physical preconditions | Effect at the round boundary |
|---|---|---|
| Inspect two open sides | Source belongs to the actor. Target belongs to the vase or another group held by this actor. | Return the actor's fixed reading on the observed pair. No movement or closure. |
| Snap a source to a target | Open source belongs to a held group. Open target belongs to V. | If the two sides are true partners, move every member of the source group into V at its true pose. Otherwise leave all pieces unchanged and return the failed pair privately. |
| Join two groups | Both open sides are held by the actor in distinct groups. | If true partners, replace the two groups with their union in the original relative poses. Otherwise leave both groups unchanged and return the failed pair privately. Joining alone scores zero. |
| Split a named shard | It is held in a group of at least two members. | Detach the shard to a singleton. Remove its incident contacts and partition the remaining induced contact graph into connected components. Each becomes a group held by the same actor. |
| Give a named shard | The actor holds it and the full channel permits a direct transfer to the specified neighbour. | Transfer its entire group intact. Only the giver spends the material action. The recipient's own action still proceeds on its earlier view. No other group is merged automatically. |

Compute closure once on the union of all successful effects in a round. Two distinct simultaneous placements can also close an interface between the two arriving groups. Credit each loose shard once. An inspection can return a reading for a target that closed during the same round because the measurement used the frozen pre-round surface. That receipt cannot reopen the target. A resource conflict, rejected command, interrupted call or omitted action supplies **no** exact verdict.

An exact test is a private lookup of whether the submitted sides are paired in the canonical answer. The lookup never suggests which alternative to try. All permitted true matches can be aligned by their original rigid transforms. That assumption removes insertion-path and orientation-search costs. A player may organize visually similar pieces by sending them to one bench without first validating a physical join.

Inspection and a direct exact test each use one material action. For a clear vase target, directly testing the fit can be rational even without a measurement. Inspection can inform a decision about committing a bench group. No scoring rule rewards inspection counts, mandates measurement before a snap or rewards activity for its own sake.

## 2.7 Solvability and scoring checks

**Constructive witness.** In the hidden contact graph compute each shard's shortest unweighted distance to an anchor. Every non-anchor must have a predecessor one level closer. Choose one such predecessor per shard with a deterministic private tie break. Proceed through the levels in order. Within one level, each owner places at most one of its pieces per round using the corresponding predecessor interface. Different children have distinct target sides even if they share a predecessor shard. This construction requires no exchanges or links and never asks an actor to place a piece owned by someone else.

If the largest per-owner shard count at level j is Lⱼ, then `Σ Lⱼ` is an upper bound on the number of rounds for that informed schedule. For example, three layers with largest owner counts 2, 3 and 1 give a six-round witness. Verify the physical steps independently with hidden truth and store the distance histogram and bound outside all prompts. This demonstrates structural reachability. Measure unaided model competence separately. A bound above 36 is inconclusive about finishing within the horizon. Retain and flag such a block. Never redraw a deal or a fracture based on this witness.

**Score conservation.** If B is the initial set of three anchors, the credited count at boundary r is the number of members of V at round r minus the three members of B. This must equal the number of distinct initially loose IDs appearing in successful snap effects through r. The denominator is `N − 3`. For the main puzzle, a successful three-piece placement changes progress by 3/42. Joining, splitting, giving and messages change it by zero. A solve occurs at the first boundary where all initially loose IDs have been credited. Record that boundary once. The current fraction must be nondecreasing. In an unfinished game the remaining loose count plus the credited count is exactly 42.

At every committed boundary independently check that the vase and all groups partition the original IDs, all anchors remain fixed, all group members have one holder, every group is connected, closure agrees with the partition, no open side appears twice and the score agrees with both the snapshot and the event history. A violation freezes the game for audit. It must never be converted into a failed placement, a draw or an agent error.

## 2.8 Required falsification cases

| Constructed case | Required observation |
|---|---|
| A bisector cuts two disconnected wall patches. | One interface, two opposite side IDs, combined area and combined perimeter. A single valid test closes both patches. |
| Two cells meet only at a point, or only along a line. | No testable interface and no edge in the solvability graph. |
| A site produces two disconnected material components. | The entire candidate is rejected and the reason is counted. |
| Two different contacts have identical shape statistics. | Both can yield very high inspection readings. Only the true opposite side passes an exact test. |
| A side changes owners twice. | Its visible dimensions are invariant. The original owner's reading is unchanged. The intermediate owner gets its own keyed reading if it inspects. |
| An actor owns both halves of a valid pair in separate groups. | Both stay open until an explicit join or placement closes them. |
| A four-piece path loses its second piece to a split. | The result is two singletons and one connected pair. Detached edges reopen. A cycle with an alternate path can instead leave a single connected remainder. |
| Two groups snap to different faces on one anchor, and touch each other. | Both placements succeed, the transverse interface closes, and progress includes all newly attached members exactly once. |
| A player gives its last group while receiving another one. | Two independent ownership changes. The newly arrived group becomes selectable next round. No action is charged for receiving. |
| Actor holding no pieces receives every loose group. | Logical capacity suffices. No board overflow, implicit combination, label collision or score change occurs. |
| A private site order, camera or seat assignment is permuted while the logical inputs and keyed identities are preserved. | The same commands give identical physical results and scores. A pure relabelling translates receipts without altering truth. |
| An oracle schedule is substituted for the model. | A replay checker can certify contact reachability. The study runner rejects the oracle as a study controller and excludes its trajectory from model-visible data. |
