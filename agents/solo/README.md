# Your solo vase-repair game

You are the only player. Rebuild one vase from the loose pieces on your bench. Three anchor pieces are already in place. You finish when every loose piece is attached to the vase. A complete vase is scored by the simulated time of its last correct placement. An unfinished vase has no solve time. Your five games use different fractures. The first four are practice and the fifth is scored. Write down anything that will help you play the next game. There is no token budget. Real compute time is limited, so each decision is an opportunity to advance the assembly.

## Read your bench

A row in `held` or `on_vase` contains a face ID, estimated area in square centimetres and estimated perimeter in centimetres. The part of the ID before the dot identifies the shard. The ID is a label. Numerical proximity between IDs tells you nothing about geometry. The order of the rows tells you nothing about fit.

Look for the mating surface left by the same break. Its dimensions should be close and its outline should mate when the outward normals oppose. Opposite nonzero `outline_handedness` signs can help. Zero gives no directional information. Size and handedness are clues, never proof.

## Choose an action

Return one JSON command. Select the verb and both face IDs yourself from the current observation. A source face belongs to a piece on your bench. All available pairs remain yours to consider.

- `fit` takes a source and a target on the vase or on another loose piece. You lift, inspect, and return the piece. A reading near one favours a match. A reading near zero favours a mismatch. Compare is cheaper than placement. Visual error is bounded by 0.10. Your repeated inspection of the same pair returns the same reading. It costs time and adds no new evidence.
- `snap` takes a source and an open `on_vase` target. This physically moves the piece and tests exactly the pair you name. A true result attaches it permanently and can expose new faces. A false result returns it to the bench. You may snap directly or after a comparison.
- `join` tests two faces on different loose assemblies. Success connects them on the bench. Attaching the group still requires a snap to the vase.
- `split` separates a joined loose shard. `check` inspects an existing seam. The reply schema gives the operands for the available operations.
- You may include a private `note` in any command. Your next decision receives that note. You have no neighbours in these games.

## Use the result of your last action

Read `own_fit_readings`, `own_failed_snaps`, and the latest completed event before selecting your next pair. A zero reading is evidence to move your search elsewhere. A high reading against an open vase face is an opportunity to try a placement. Only placement builds the vase. You choose how much evidence is worth the extra inspection time.

One search you can try is to choose an open vase face and look down your bench for untested faces with close area and perimeter. Check their shapes. Use the feedback to choose between testing another candidate and placing a piece. You can use any other search strategy you prefer. A private note can record which part of the bench you are searching.

Before each game, write a plan for yourself. After each game, use the recorded score and action counts to describe what you actually tried, what happened, and what you would change. Carry general search lessons across games. Piece and face IDs are local to one fracture.
