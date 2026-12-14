# Logical swarm trials and decision log

## Active iterated protocol

The current ten-agent study uses revision 3 comparison movements, owner-local edge inventories, individually addressed exact snaps, and graph-limited communication. A helper can choose a candidate for a shown edge. Accepted joint comparisons reserve both agents until the shared reading is delivered. Agents can also consent to an exclusive collaboration for a specified simulated duration. Only the tenth completed vase is scored on solve time. Real compute, cumulative model tokens and partial progress are recorded separately. [Run instructions](../README.md#iterated-mistral-assembly-trials) · [Architecture review](ARCHITECTURE_REVIEW.md)

## Earlier three-agent protocol

Three local Mistral agents choose fully addressed actions on a ring. Each scored group receives ten fresh fractures. The strategy and no-memory groups solve the same fracture at each iteration, with the same ownership, positions, speeds and measurement seed. Both groups write individual strategies before and after every trial. The strategy group alone can read its prior post-trial summaries during the next planning phase.

The model sees face inventories, reachable neighbours, pending requests and its own experience. It can compare any legal pair or repeat a comparison. It decides whether to snap. A physical placement check returns the exact answer for the particular pair attempted. A failed attempt returns the shard to its starting pose. An agent can also ask for or give a second opinion, request or perform transfers, exchange messages, and work on a bench assembly. See the full-action entry at the end for the complete action vocabulary and the decision-budget convention.

The sections below preserve the successive proposals, changes and checks. The earlier 600-second ceiling, disjoint fit score bands and ranked face-pair lists belong to superseded experiments.

## Trial clock

The original proposal below used a 600-second simulated cap. The implemented pilot removes that cap and removes PyBullet from scored trials. The logical state owns shard locations, face occupancy, verified bonds, agent availability, messages, and pending actions. No worker sleeps to simulate motion.

Use a virtual event queue. A legal action starts at the current simulated time and schedules a completion at `start + duration`. The scheduler jumps to the next event. An agent sees results only at completion, and messages arrive at their scheduled delivery times. Agents available at the same time choose from the same world snapshot. Resolve conflicting requests in a seeded order, reserve the affected shards, faces, and recipients at acceptance, and release reservations when the operation completes. Requests that lose a conflict can decide again after a bounded retry delay. Model latency and batching never advance the simulated clock. At 600 seconds, count only placements completed by the cap.

Record distinct time measures. Sum action costs for cumulative work, and also report the virtual elapsed time for the trial. If two agents perform independent actions lasting three seconds at the same time, the work score increases by six seconds and elapsed time by three seconds. Count a joint action once for total operation duration and record both participants' occupied time separately.

Calibrate action durations once against existing motion timing, then freeze the table for a sweep:

| Action | Virtual duration |
| --- | --- |
| Fit against a held or exposed face | Fetch and approach + inspect + return |
| Snap a shard to the assembly | Fetch + move and align + seat and verify |
| Give a shard | Fetch + transfer + receive |
| Join or split on a bench | Fetch or reposition + align or detach |
| Request, accept, or decline a comparison | Fixed transaction cost; accepted comparisons also occupy both agents for the inspection |
| Message | Fixed delivery delay and the existing message budget |
| Wait or invalid action | Wake on a relevant event or a bounded retry timeout |

Begin with measured median durations from representative old motions. If travel distance matters, use a deterministic bench-to-bench or bench-to-vase distance divided by nominal movement speed, plus fixed pickup and inspection time. Log the duration table version and any distance terms.

## Trace and identify sibling faces

Each cut creates two mating fracture faces. When generating new assets, retain the common cut trace and endpoint or vertex correspondences before splitting and independently indexing the shards. Here “edge” is the boundary of a fracture face; verification should also use the surface when a trace alone is ambiguous.

Resample each ordered boundary by arc length. Store perimeter, area, segment lengths, turning angles, and representative surface samples in physical units. Compare traces after rigid alignment, searching cyclic offsets for closed loops and allowing reversed traversal for opposite sides. Check full-scale positional residual and opposing normals. Use a fast descriptor to shortlist pairs and geometry to measure a match.

For deterministic verification, store a private table of sibling face pairs and their canonical mating transforms. Validate each pair's trace or surface against that table during asset generation. For old assets, reconstruct using reference transforms and geometry, then audit for missing, ambiguous, and nonreciprocal matches before using an asset in a scored trial. A descriptor alone cannot guarantee unique mates on symmetric or near-identical cuts. Keep the private table out of agent observations so network comparisons still measure discovery.

## Legal actions and locked bonds

The agent can select compact, per-observation option IDs. A snap option uses an unreserved shard that the agent holds, an unused face on that shard, and an exposed, unreserved face on a placed shard. Check ownership, visibility, occupancy, and reservations again when accepting the action. Sending an out-of-range option cannot move a shard. If options are paged or ranked, keep all legal pairs reachable and rank using only agent-visible information.

At snap completion, verify the private sibling pair and the canonical transform in the current assembly frame. A correct snap creates a permanent verified bond. A wrong snap returns a deterministic rejection and leaves the shard held and both faces free, while charging the snap attempt duration. Make verified bonds impossible to remove or split in the engine. Any remaining remove operation applies only to explicitly supported provisional bench joins, never to verified vase attachments. Exploratory fit readings can retain the configured noise, while snap verification is exact in logical state and never injects noise.

## Logs and final render

Write a versioned trial header with asset and descriptor versions, topology, seed, model, and action costs. Append each action and message with simulated start, delivery or completion, actor, arguments, acceptance, duration, result, and any affected shard, face, or pose. Keep inference latency, token counts, rejected choices, and cumulative work as diagnostics. Persist final scores and a world digest.

Replay the final selected trial per graph and agent count from the action and message log. Animate logical start/end poses across their scheduled intervals, including simultaneous motion and message deliveries. Use the logged mating transforms for placement. Rendering does not run physics to decide outcomes or change scores. Play up to 30 seconds of simulated action in real time at 60 fps. For longer trials, increase playback speed to fit the complete action log into 30 seconds. A 600-second trial plays at 20×. The renderer can verify its reconstructed final world against the digest.

## First pilot

Build the asset validator and the event scheduler before involving a model. Test a known true match, a near-match rejection, an occupied face, a conflicting simultaneous snap, a locked bond, and a completion that crosses 600 seconds. Verify that changing inference batch size doesn't change the result for the same recorded decisions. Then run matched 10-agent pilots with the old and new model on the same seeded asset and graph. Measure useful actions, rejected choices, correct retained placements, and wall-clock time alongside both virtual time metrics. Keep the versioned pilot scores separate from the previous physical sweep.

## Implemented pilot revision

The Mistral pilot uses a 30-minute wall-clock limit for ten iterations and no shared simulation-time cap. The small pilot also limits each of three agents to 12 decisions per iteration. An exploratory fit tests a single precise pair, then returns a repeatable reading in 0–0.1 for a mismatch or 0.9–1 for a match. A snap returns a Boolean and is permanent on success.

Comparison costs 0.20 simulated seconds. A snap costs 3.00 simulated seconds, including a fixed 2.80-second movement allowance. These are pilot constants pending calibration. It logs cumulative action time, event-clock time, and actual trial runtime. The verifier is a separate process. The pilot's sibling map is stored outside the workspace in an owner-only directory. Mistral receives only the candidate options built from descriptors, its own results, and messages. It has no filesystem or verifier tool. The current renderer displays the final trial as a board replay with recorded action and message timing.

## Kinematic timing and 3D replay

The next pilot replaces the fixed snap movement allowance with a planned hand reach and shard path. Use the previous table's station radius and bench spacing. Start the shard above the bench, lift it, carry it to the target's approach point, align it, check the snap, and release it. An unsuccessful snap returns the shard to its initial position and orientation. The reach and carry times follow the same minimum-jerk duration calculation as the physical runner, using peak speeds of 1.2 m/s and 12 rad/s and a peak translational acceleration of 10 m/s² at the established speed factor. A remote descriptor comparison still costs 0.20 s. The snap check itself takes 0.20 s after the move. Store the motion segments in the host replay log and delay the agent's Boolean result until the travel and check finish.

The final iteration reuses the physical recorder's textured table and vase cameras, station markers, graph, and message beads. Rendering interpolates the recorded poses and rotations. PyBullet provides the 3D scene and camera output during rendering; the scored trial runner does not invoke it.

## Decision log and open checks

### 2026-12-13

- Paused the Qwen physical sweep. The installed Ollama build serialized Qwen 3.5 requests. A local benchmark verified four Mistral slots, so Mistral is the logical pilot model.
- Removed the shared simulation-time cap and kept a hard 30-minute wall budget for each ten-iteration batch. The prototype has a separate per-agent decision limit, recorded as a stopping reason. A run stopped by either limit is a censored observation.
- Made an attempted snap provisional until the exact verifier returns. A failure restores the held pose and only a verified match becomes a permanent placement. Kept comparison noise separate from the snap verifier.
- Replaced the fixed movement allowance with reach, grasp, carrying distance, rotation, check, and release. Reused the previous 3D scene and minimum-jerk speed limits. The camera runs during replay only.
- The timing pilot reused one asset with shuffled ownership. It tested neither retention across fresh fractures nor learning from strategy notes. Its audit found 270 successful snaps, 270 messages, and zero exploratory fits. Zero observed snap errors therefore cannot validate noise or live recovery.
- The current noise implementation puts scores in disjoint bands, 0–0.1 and 0.9–1. At the 0.8 threshold it cannot change the fit decision, even when a fit is called. Keep the exact private verifier for placement. For the next pilot, apply 10% noise to a continuous geometry-derived compatibility measurement, include near-threshold competing pairs, and measure decision flips. Do not inject a target quota of wrong snaps into reported results.

### Verification checklist

- [x] Verify a false snap followed by a successful fit and snap. The failed piece remains available, the hand returns it to its starting position, and the next action waits for completion. Cover this with a deterministic test.
- [x] Audit scheduled and completed records, terminal placements, the wrong-snap denominator, and mechanism coverage. Flag zero fits, zero wrong snaps, and unmatched events explicitly.
- [x] Verify that a 0.20-second comparison is faster than a snap, and check logged snap segments against the linear and angular limits.
- [ ] Use one rules engine and log schema for both logical and physical execution. Match scripted action acceptance, message delivery, face occupancy, score, and terminal placement digests. Establish tolerances for logical trajectories versus physical reference trajectories.
- [ ] Recover the full original action surface and timing where it is part of the experiment, including graph-limited transfers, comparison requests, and delivery latency. Keep both operands agent-authored in every backend.
- [x] Pre-generate ten new Voronoi fractures with deterministic, distinct seeds. Verify unique geometry digests, connected shard graphs, reciprocal faces, independent public shard/face IDs, and the recorded number of eligible pieces. Pair the same fracture order with a no-memory control. Keep iteration ten held out.
- [ ] Recreate each agent's inbox, evidence, notes, events, and model context on every reset. Carry forward only its explicitly edited, bounded strategy log. Track the prompt and strategy hashes, and test that prior IDs, messages, and hidden verifier data do not reappear in a new observation.
- [ ] Record every model observation, independently ordered inventories, raw reply, parser failure, usage, and latency. Add stable event IDs, scheduling decisions, time and score breakdowns, pose changes, per-agent strategy edits, asset and code digests, and initial and terminal state checksums. Store privileged data separately from agent-visible logs.
- [x] Replay every complete trial without an inference call and compare its final state and score exactly. Keep only the final video per condition, using the established two-camera 3D scene and sped-up playback. Save the plot and all logs for every iteration.
- [x] Gate the noisy pilot on actual fit usage and a controlled false-snap recovery fixture. Report live error counts with denominators, and flag a ceiling effect or missing mechanism coverage before interpreting a learning curve.


### Independent face selection and experimental exclusions, 2026-12-13

The kinematic Mistral baseline exposed precomputed specific face pairs in a numbered choice list. The host calculated descriptor distance for the Cartesian product of held and open faces and sorted by that distance. The model could name a list index. A fixed program selecting the first snap reproduced all ten score and timing records without inference. The coarse-bucket follow-up still nominated pairs. It was stopped after six complete strategy trials and excluded together with the ranked baseline from model-performance comparisons. Raw logs remain under `runs/llm/paired-mp0L2r` and `runs/llm/kinematic-mistral-VVMcWa`.

The independent interface passes two separate face inventories sorted by numeric ID. Each row holds a face ID and an agent-specific rough area and perimeter. Similarity is computed only for an agent-initiated fit of two named faces. A snap submits both face IDs to the private exact verifier after ownership, occupancy, and reservation validation. A wait, invalid ID, and legacy choice index can never trigger a substitute placement. The host also checks physical contacts of already placed faces. No LLM has filesystem, verifier, or execution tools.

The current experiment uses three Mistral agents on a ring, 30 shards and 12 decisions per agent per fracture. This independent pilot action surface supports fit, snap, wait and neighbour broadcasts. An agent may compare against a different held shard or an exposed face. Each score records whether the puzzle was solved or the budget ran out. An early stop with zero placements yields no solve time.

- [x] Generate ten connected, separately seeded 30-shard Voronoi puzzles with reciprocal fracture faces, shuffled shard IDs and three anchors. Store private assets outside the workspace. Use identical assets, start states and trial seeds in both arms.
- [x] Reset messages, readings, rejected placements, event queues, poses, ownership and model conversation on every trial. Only the strategy arm receives its own explicitly saved note from the preceding trial.
- [x] Record the exact model-facing observation, serialized request, reply, usage, reflection and action arguments. Verify on replay that every scheduled fit and snap exactly matches a preceding raw reply by its actor.
- [x] Replace oracle-based exploratory fit bands with a continuous geometry score plus stable bounded noise. The 0.8 crossing flag is an analyst's diagnostic. It controls no agent action.
- [x] Verify that a failed snap returns the shard, allowing an independent agent to try another pair. Unit tests also reject invalid and index-only requests, and fail if an unrequested pair comparison occurs.
- [ ] Establish agreement on all scripted physical and logical actions. The matched physics comparison so far covers one successful assembly sequence. Graph transfers, bench assemblies, individual compare requests, and planning exchanges still require timing and replay parity before a full-network experiment.
- [ ] Establish live mechanism coverage for independently chosen incorrect snaps and subsequent recovery. A scripted test or a successful solve with zero fits cannot supply that evidence.
- [x] Expose remaining turns and scoring in the full-action cohort. The later protocol removes voluntary wait and permits re-comparison on every eligible turn.

To reproduce the historical turn-capped pilot, use commit `0b48cdb` and the commands below from the repository root, with a fresh results directory and an owner-only private directory outside the workspace. Ollama must be serving the recorded Mistral build. The external timeout also bounds reflection and rendering.

```sh
export PYTHONPATH=.
.venv/bin/python scripts/paired_trials.py "$RESULTS" "$PRIVATE" --prepare --seed-base 60000
timeout --kill-after=3s 1797s .venv/bin/python scripts/paired_trials.py "$RESULTS" "$PRIVATE" --decisions 12
.venv/bin/python scripts/check_paired_trials.py "$RESULTS" "$PRIVATE"
.venv/bin/python scripts/probe_fit_decisions.py "$RESULTS"
```

### Full action protocol on branch v2

The default paired runner now gives each agent the complete action vocabulary on every turn. Held faces, exposed faces and neighbours' face IDs are listed separately in ID order. These lists specify every allowable combination without suggesting a partner. Any owned face can be compared, including a previously compared face. Free faces on separate owned bench assemblies can be joined, split and checked. A tested wrong join or snap returns to the bench. Verified vase placements are permanent. A group of verified bench pieces moves rigidly on placement or transfer.

Agents can request an independent comparison, accept it, decline it, offer a piece, ask to receive one, accept a transfer, give directly, or send arbitrary text to one neighbour or all neighbours. A message can accompany another action. The observer sees active proposals, the actor's own readings, received messages, and the turns remaining. Each agent chooses action arguments and recipients. The host enforces graph edges, possession, availability and consent. Waiting is absent from the vocabulary. An invalid or conflicting choice is logged and returned to the agent.

Before each trial every agent writes its intended strategy. Afterward it summarises what it did and the feedback it received. The treatment passes that bounded post-trial strategy into the same agent's next planning call. The control starts each planning call with empty prior memory. Each arm retains thirty pre-trial and thirty post-trial summaries for analysis. The historical limited-interface cohort can be reproduced with `--limited-interface`. The full-action cohort used fresh seed sequences starting with 71001 and a fixed twelve turns per agent. The decision cap and exact placement rule change the experimental task relative to the original 600-second physical baseline.


### Verified pilot outcomes

Both arms completed ten iterations within a combined 748.2 seconds of wall time. All twenty inference-free replays reproduced the events, model observations, placement counts and simulated times. The two trial-10 videos each contain 1,800 frames. The audit compares matched start states and stores cryptographic checksums for the trial log, both strategy records and terminal state. The collection code is recorded on v2 in commit `492e6b7`. Later changes record inspection and split motions for future runs. Neither action was selected in the scored cohort.

Agents made 311 fit measurements, sent 286 valid comparison requests, accepted zero requests and attempted zero snaps. No live recovery or solve-time improvement could be estimated. At a true held-to-vase match an agent chose to request another opinion. A noisy-versus-clean next-action probe changed once in an initial comparison but gave the same action in all ten confirmatory calls. Physical equivalence outside the matched historical assembly and a robust behavioural effect of noise remain open. Full counts, plots and raw logs are in [the result record](../results/v2/README.md).

### Wall-clock-only rerun and design review

Removed the assistant-selected twelve-turn limit from the live trial commands and model prompts. Each arm gets the same 68-second wall-clock admission window per fracture. A started decision batch completes and the discrete-event scheduler drains outstanding physical actions and deliveries. A logged admission-close event permits exact replay of this externally timed boundary. The same ten fracture assets were reused to compare against the earlier pilot. Both arms completed in 25 min 29 s and zero snaps were attempted. All 20 histories replayed exactly. The 30-minute overall watchdog includes both conditions, planning, reflection, and the two final render passes. The gallery overlays logged face comparisons in the original scene without inventing physical travel. [Design review](EXPERIMENT_REVIEW.md) · [Rerun evidence](../results/v2/wall-only/)
