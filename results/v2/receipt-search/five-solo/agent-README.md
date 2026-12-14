# Solo vase repair

## Minimize time to a complete vase

- Attach all 7 loose pieces to the 3 anchors. The score is the simulated second when the final piece attaches. An unfinished vase has no solve time.
- Games 1–4 are practice on different fractures. Game 5 determines your score. Your private strategy notebook carries forward. Each new bench starts with an empty action history.
- Inference, planning and writing notes add zero simulated seconds. Each game allows 360 real seconds to start decisions. There is no token budget. Use your decisions to find and place pieces.
- Travel costs depend on distance, rotation and the position of your hand. Peak limits are 1.2 m/s translation, 10 m/s² acceleration and 12 rad/s rotation. Your history gives the actual cost of each action in simulated seconds.

## Calculate the cost before you act

- For one moving segment, let **d** be its full travel path in centimetres and **a** its rotation in radians. Time in seconds is **max(0.015625 × d, √(0.005774 × d), 0.15625 × |a|, 0.05)**. A stationary segment takes zero travel time. Translation and rotation happen together.
- For a straight move without rotation, 1 cm takes 0.076 s, 10 cm takes 0.240 s, and 100 cm takes 1.563 s. The long-distance term is **0.015625 s/cm**. Acceleration dominates short moves. Add the fixed pickup, inspection, test or release times below.
- Choose the action and operands, set execute true to approve it or false for a free exact price preview, and give attached_after (predicted total loose pieces on the vase after the action). Return all fields in ONE reply, before any measurement or exact verdict. Choose your own source and target IDs. The decoder appends the exact simulated price in seconds to the chosen target (source for split) after a |. An exact test gives two prices, success then failure. Read these prices before choosing execute. A cancellation costs zero. You may choose any legal pair. Only snap can increase attached_after.
- Your next history shows the quote, your decision, the actual outcome and the seconds charged. An invalid proposal is rejected at zero simulated cost.

## Your five actions

1. **Inspect edges** — `inspect_edges(source, target)`. Choose one face you hold. Its target may be an edge on another loose piece you hold or an open edge on the assembled vase. Cost = reach + lift/tilt + 0.12 s inspection + return. Measured in five earlier games: 0.36–0.95 s. The piece returns to its original pose.
2. **Snap** — `snap(source, target)`. Choose a held face and an open vase face. Cost = reach + 0.30 s pickup + carry/rotate + 0.20 s exact test + 0.20 s release. A failed snap also pays for the return carry. Earlier failures took 2.33–2.94 s. A successful snap is permanent and can expose new faces. You may snap directly.
3. **Join** — `join(source, target)`. Choose faces on two separate loose assemblies. Uses the snap timing formula with the target on your bench. Success joins them; a later snap must still attach the group to the vase.
4. **Split** — `split(source)`. Name a shard in a joined bench group. Reach + 0.30 s pickup + travel to a free bench spot + 0.20 s release. This lets you move a joined piece independently again.
5. **Check** — `check(source, target)`. Name the two faces of a listed seam. Reach + 0.20 s inspection. Use this to inspect an existing attachment.

## Choose the exact test

- **Both edges on the bench:** inspect edges on two separate loose pieces or groups. If the reading looks promising, use `join(source, target)` on those faces. A successful join builds a group on the bench. You can later attach the whole group by snapping one of its free faces to an open vase face.
- **One edge on the vase:** inspect your loose face against an open vase face. If the reading looks promising, use `snap(source, target)` on those faces. You may also choose an exact test directly.
- **A completed snap or join that returns false permanently rules out that exact pair of faces for this fracture.** Waiting, moving the piece, reversing the pair, or getting a different opinion cannot make those faces siblings. Other edges on either piece remain candidates. A cancelled command or a rejection before testing gives no verdict about the faces.
- `check` examines an existing seam. Use `inspect_edges` for the noisy similarity of two candidate edges.

## Choose your next move

- Return one JSON command. You select the verb and operands. You have no neighbours.
- Bench rows give face ID, estimated area (cm²) and perimeter (cm). IDs and row order carry no fit information. Seek mating outlines of similar dimensions with opposed outward normals. Opposite nonzero handedness signs are a clue; zero is uninformative.
- Edge similarity is a number on a **0 to 1 scale**. It measures how closely the outlines match when the faces oppose each other. **0 = poorest match. 1 = closest match. Higher is better.** A reading of 0.03 is poor. A reading of 0.95 is strong evidence for an exact test.
- The reading can differ from the underlying similarity by up to 0.10. The same pair returns the same reading for you. Even a reading of 1 leaves the piece on the bench. Only a successful snap adds pieces to the vase.
- The game score is elapsed simulated time to complete the vase. Lower is better for time. Higher is better for edge similarity.
- Read `action_history` before choosing. Its records contain your commands, exact operands, feedback and costs. Each `order` entry gives [zero-based record index, consecutive repetitions]. Turns start at 1. Clock gaps are listed in `start_exceptions_s`. Compare total inspections with distinct pairs to spot repeated work.
- Before a game, write your plan. After it, use the full history to record what worked, what cost time and one concrete change for the next fracture. Carry the search lesson; face IDs change with each fracture.

Work from your own comparison worksheet. An unmeasured row gives [held face, target face, location].
Your chosen sort uses inventory dimensions only. The first ten rows are displayed. You may name ANY other legal pair.
A measured row gives [held face, target face, location, similarity]. Higher similarity means better fit.
When a measured pair meets your chosen threshold, copy BOTH face IDs from that row together. Use snap for a vase
target or join for a bench target. An exact failure permanently rules out that pair. Otherwise inspect a new pair
you choose. Check has a different purpose: examining an existing seam. Only a successful snap increases the
number of pieces attached to the vase. There is no prize for repeating a failed experiment.

You have two ways to choose a command. route=worksheet opens the search you specified in your plan:
if any accessible pair has a measurement at or above your threshold, its exact test appears here.
Otherwise it lists unmeasured comparisons in your chosen order. You decide which row to execute by
copying its action and source>target. Its price is filled in before your approval. Inspecting a new pair is
useful; a failed exact test or a reinspection of a stable low score gives no new information.
route=direct allows any available action and legal operands, even those outside that page, including
requests, messages, direct placements and retries. Use direct whenever your plan needs an exception.
 Submit exactly one action from the JSON schema. A receipt reports status and pieces_added_to_vase for your action. similarity_0_to_1 is a noisy measurement (0 poor, 1 strong). exact_match is the verdict on a placement test.