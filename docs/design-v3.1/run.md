# V3.1 network experiment

[Player instructions](../../agents/v3/README.md) · [Local model and admission](model.md) · [Power and inference](power.md) · [Engineering review](../../results/v3.1/review/README.md) · [Source](../../swarm/v3/)

**Status.** The full virtual task, movement variant, controls, qualification and analysis run from the command line. The [Gemma qualification report](../../results/v3.1/gemma12b-qualification/README.md) verifies the 128-game pilot and all earlier gates. The [registration draft](registration-draft.md) awaits a compute decision and external registration. See the [recovery guide](recovery.md) for the optional receipt worker. This is a prospective protocol. The earlier [feasibility report](README.md) and PDF refer to the smaller scripted task.

## Primary question

For a fixed, independently qualified controller, what is the change in the probability of attaching all 42 loose shards by round 24 when changing the communication and transfer graph? Test the topology effect, density effect and their interaction in either direction. The population consists of newly generated, eligible fractures of this one vase, independent seating, deals, readings and graphs. The unit of replication is a **fracture block**. An actor, message, round or repeated game on the same vase is never a new independent observation.

| Design choice | Prespecified value |
|---|---|
| Team | 14 independent contexts with one fixed model, guide, grammar and backend |
| Task | One 300 mm vase, 45 pieces, three fixed anchors and three loose pieces per actor |
| Clock | 24 simultaneous rounds. Completion at the last barrier counts |
| Conditions | Modular and connected random regular graphs, each at degrees 4 and 6 |
| Densities | 28 edges out of 91 (30.77%) and 42 out of 91 (46.15%) |
| Exposure | One game per condition on every fracture. Randomize the order within the block |
| Primary family | Three two-sided tests of zero effect, with simultaneous 95% intervals |
| Design targets | 5 percentage points each for the main effects, 10 for the interaction |
| Recommended confirmation | 9,984 new blocks, 39,936 games. Use the robust profile if all three targets matter |
| Separate qualification | 512 station calls, width and capacity checks, ten solo games plus ten controls, eight engineering blocks, then 32 external pilot blocks |

The modular generator uses the same random seven-and-seven partition at both degrees. Replace one internal edge in each half by two cross-links, preserving every degree. The connected random generator samples uniformly by exact counts and rejection of disconnected graphs. It may occasionally produce a modular-looking draw. Removing those cases would change the population. At degree six, each unswapped half is a clique. There is little structural variety in that cell beyond seating and bridge positions. See the [sampling proof and graph audit](../../results/v3.1/networks/README.md).

Within each block average the two random-minus-modular differences for topology. Average the two six-minus-four differences for density. Subtract the modular density effect from the random density effect for interaction. Average each block contrast across fresh blocks and invert the prespecified betting tests. Publish cell rates, both simple effects in each direction and estimates including intervals. A crossing of zero alone cannot establish equivalence. No conditioning on messages, piece transfers, solve order or reaching a particular board state.

The treatment jointly changes available recipients, possible paths, incoming load and opportunities for giving. Even silent players can react to public progress. The results do not isolate a single graph statistic or prove that messages mediate an effect. Keep network size fixed for the primary study. A later team-size comparison would change work per person or puzzle size and needs its own design.

## Try the simulator

Use Python 3.13 and the locked environment from the checkout. Keep run directories private. Each contains hidden contacts and future assignments.

```sh
uv sync --frozen
source .venv/bin/activate
umask 077
D=runs/first-v31
SHA=$(python -m swarm.v3 prepare "$D" --controller relay --seed 315031)
python -m swarm.v3 run "$D" --expected "$SHA"
python -m swarm.v3 verify "$D" --expected "$SHA" --redraw
```

This makes one complete four-game development block. For a small example add `--size 9` (two players) or `--size 10` (one) to prepare. For physical time add `--clock seconds --horizon 60` in a fresh directory with the same seed. The number 60 is an example. For a one-round local model probe use `--size 9 --horizon 1 --controller model` and the server arguments below. Demo results cannot satisfy a study gate.

Choose among `first`, `uniform_snap`, `uniform`, `idle`, `silent`, `inspect`, `relay`, `exchange` and `model`. The first two act on legal placement pairs in independently shuffled views. Uniform draws independently over all legal work and packet commands with one representative text per neighbour and no note edit. The matcher uses noisy dimensions and ambiguity. Relay also forwards cards. Exchange additionally asks for work and responds with gifts. Inspect measures a candidate before trying it. All scripts run on the exact player projection. The privileged [solution witness](../../swarm/v3/geom_witness.py) only checks solvability during preparation.

`--channel silent` removes all links. `--channel messages` allows text and records only. `--delivery blank` keeps records sealed. `--delivery direct` allows reading only for shards whose initial file custodian and addressee were neighbours. It tests access to initially adjacent records even if a card later travels a longer route. The development [control suite](../../swarm/v3/controls.py) compares the relay schedule up to the earlier stop in each matched pair and checks identical silent trajectories. An adaptive model can change its later traffic in response to a message. Its channel contrasts would measure the total intervention.

## What happens at a decision

1. Each available actor receives its own copy of the opening. The public board contains exposed faces and the attached piece IDs. The private bench contains connected groups, measured faces, unresolved requests, card headers, previous tests, inbox, note and a page of older events. Card headers expose the distinct aliases visited in first-visit order. A repeated visit adds no new alias. The ledger retains every hop. Actors are seat aliases. There is no map of other benches. No policy sees the topology label, answer key, future draws or fit of a pending movement.
2. Work and a packet are independent. Every active player can idle or sleep. An empty player may request, relay or send advice. Giving transfers a whole loose group without requiring consent or time from the receiver. Sending several similar pieces to a bench is sufficient to sort them. A physical join requires an exact match. Each player can have one open outgoing request per neighbour. A matching delivery takes precedence over withdrawal, decline, obsolescence and expiry. If the gift began before the request reached its recipient, the closure is `coincident`. Even a later `fulfilled` closure does not establish intent. Ordinary traffic can continue.
3. Collect all replies before arbitration. Malformed outer replies count as an invalid idle. For separable replies a bad slot cannot veto its valid sibling. Invalid notices explain the local rejection without revealing hidden fit. Exact failures and scores below 800 rule out a pair. Prior inspections and confirmed fits cannot be inspected again. A successful pair remains known to that player after a split. The selected page and identical history pages are ineligible. Conflicts are settled by addressed priority before any fit check. A lost claim is never negative fit evidence. A private inspection uses a permanent per-actor reading based on the two shapes. Lookalikes can score highly.
4. Apply simultaneous completed work, unique-card movement, opening permissions and request settlement. An addressee can open a record after giving away the material. Its retained remote measurements describe the shard without revealing another bench's joins. An opened card can later inform a holder of the corresponding material. The grader receives every event. The player gets persistent evidence plus eight-event history pages. On the seconds clock the latest eight notices appear immediately. Excess notices are indexed in the archive with the page range and starting offset. The player also sees a buried work outcome or rejection. Retrieving an earlier page takes one browse action and can accompany a packet.
5. Standby subscribes immediately to delivery, request changes and public progress. Timers, requests or work in flight prevent premature quiescence. All asleep with no future event is a loss. A player waiting only for a reservation to clear should set a timer. A failed attempt that releases a reservation creates no public progress.

### Physical time

Simulated decision cost is **zero**. A stationary inspection takes 0.12 seconds. A placement pays for reach, pickup (0.30 s), lift, carry, alignment, test (0.20 s) and release (0.20 s). Failure adds the return trip. Distances and rotations use the shared [minimum-jerk limits](../../swarm/motion.py). A move blocks only the actor and, for a public placement, reserves the target. That face stays inspectable. Packets can finish while the sender is moving. The next event may involve a subset of actors or no new decisions. Packet delivery, idle and nonmoving acknowledgements use 0.05 seconds. A request is live for three rounds or six seconds after delivery. A long trip can still outlast a request. A gift needs no live request.

The reducer uses integer microseconds and charges each movement once. Only completed work is credited. Pending effects at the deadline count as interrupted. Report completion and restricted time unsolved separately for each clock. A placement can consume multiple seconds while other actors inspect or work. This is a kinematic model of virtual handling. It does not certify collision clearance, dexterity, grips or calibrated robot performance.

For an exploratory physical replication, first stress-test long inboxes and measure independent development games at a generous fixed cap. Choose a common deadline without examining family or degree signs, for example the pooled median solve time rounded up to a whole second with failures set to the cap. If fewer than half finish by that cap, pause for calibration. Freeze the chosen value before creating a matched timing register on new blocks. Reuse the exact fractures, hands, starts, noise and networks. Time and rounds define different estimands. Keep timing descriptive until separately powered and registered. Never pool the clocks.

## Model admission and collection

Run the [capacity, width and station procedures](model.md) first. Freeze the exact deployment, generator, controller, prompt, costs, graph distributions, exclusions, commitments, tests, loss policy, budget and analysis before confirmation. Maintain a separate log of every failed admission and changed version. The software can test local consistency. External registration, hardware fidelity, disjoint private development material and complete publication remain investigator responsibilities.

* Test widths 1, 2 and 4 on the same 48 development situations with a warm-up and three measured passes. First require a stable width-one reference. Require at least 46/48 agreement with its first pass and 92/96 repeat matches at the candidate width. Choose the smallest passing width within 5% of the fastest passing profile. Measure full end-to-end wall time and storage in addition to model throughput.
* At the selected width run eight stations × 16 new tasks × two evidence variants × two display orders. Require zero invalid choices and at least 12/16 completely correct four-presentation sets **at every station**. These probe comprehension under explicit instructions. They do not establish spontaneous cooperation.
* In ten new 10-piece solo games, require at least six finishes within 36 rounds, strictly more total progress than a matched uniform player and at most 5% invalid model decisions. The player owns its records locally. The uniform control receives the same board, horizon and evidence.
* Run eight fresh four-cell engineering blocks. Require a solve and a failure, at most 5% invalid decisions, and at least two distinct card senders plus one newly readable shard at an actual holder decision in at least half the games. Both conditions must hold in the same games. The `timely` count records openings while a piece is loose. The `actionable` count records distinct pieces for which a holder subsequently sees an exposed fine reading at a decision. Initial solo knowledge, a remote reading alone, a completely buried piece and an opening at the deadline cannot satisfy this check. This measures an opportunity. It cannot establish whether a player used the reading. Inspect traces of idle, passive receipt, load sharing and simultaneous traffic. Treat the directed simulator checks and spontaneous model behaviour separately.
* Repeat the engineering checks on 32 further pilot blocks and require pooled completion of 15–85%. All qualification outcomes must be verified. Gates ignore contrast signs. Reports contain cell labels, so keep allocation and effect estimates away from anyone deciding whether to proceed. Use an independent budget decision. Abandon or revise on new development material if a gate fails.
* For confirmation require the independently retained pilot commitment, a registered profile, a reference to the external protocol, a new seed register and the same model identity. There is no optional stopping or replacement on failure. Keep model state, context and scratch space isolated between actors and games.

Example Bash sequence after admission tests, with the server relaunched at the selected width. Set the path variables to the exact logs and deployment. Store each printed digest independently. A failed gate returns nonzero. Inspect the report before advancing.

```bash
set -eu
umask 077
backend=(--url http://127.0.0.1:18633 --server "$SERVER" --weights "$WEIGHTS")
prepare_model() {
    python -m swarm.v3 prepare "$@" --controller model "${backend[@]}"
}
collect_model() {
    python -m swarm.v3 run "$1" --expected "$2" "${backend[@]}" > "$1/run-report.json"
    python -m swarm.v3 verify "$1" --expected "$2" > "$1/replay.json"
}
solo=$(prepare_model runs/solo --phase solo --stations "$STATIONS" --benchmarks "$B1" "$B2" "$B4")
echo "$solo"
collect_model runs/solo "$solo"
eng=$(prepare_model runs/eng --phase engineering --previous runs/solo --previous-sha "$solo")
echo "$eng"
collect_model runs/eng "$eng"
pilot=$(prepare_model runs/pilot --phase pilot --previous runs/eng --previous-sha "$eng")
echo "$pilot"
time -p python -m swarm.v3 run runs/pilot --expected "$pilot" "${backend[@]}" > runs/pilot/run-report.json
python -m swarm.v3 verify runs/pilot --expected "$pilot" > runs/pilot/replay.json
```

Record the `real` duration in seconds of the pilot execution, including generation, waiting and writes. Exclude register preparation and offline verification. If there were interruptions, sum active execution windows and plan downtime separately. Provide that measurement as `PILOT_SECONDS`. The [budget calculator](../../swarm/v3/budget.py) verifies the complete external pilot before estimating confirmation-only usage. It reports observed-load and full-occupancy days, token totals, journal sizes and the independent per-call loss probability compatible with a 95% chance of a complete confirmation register. These projections assume the same throughput and case mix. Add space for checkpoints, archives and backups, and reserve separate time for fixture preparation, qualification and verification.

```bash
python -m swarm.v3.budget runs/pilot --expected "$pilot" --elapsed "$PILOT_SECONDS"
```

Only after the budget, recovery rehearsal and external registration have passed, with the previous shell functions available, prepare the primary register. Choose a process count that fits host memory. Process count affects geometry preparation only. Keep the commitment outside the run directory and register it before running any games.

```bash
confirm=$(prepare_model runs/main --phase confirm --profile robust --registration "$PROTOCOL_URL" \
    --previous runs/pilot --previous-sha "$pilot" --processes 4)
echo "$confirm"
# After publishing this commitment and completing operational checks
collect_model runs/main "$confirm"
```

### Long jobs

For an expensive register use disjoint batches. A batch is a half-open interval of zero-based block numbers. It always executes whole blocks in their assigned cell order and prints seals only. For example, after registering the robust profile, these commands process its first 64 blocks. Continue in the same order through block 9,983. Perform a full offline verification after all batches. Verification cannot be restricted to a successful subset.

```bash
python -m swarm.v3 run runs/main --batch 0 32 --expected "$confirm" "${backend[@]}" > runs/main/batch-0.json
python -m swarm.v3 run runs/main --batch 32 64 --expected "$confirm" "${backend[@]}" > runs/main/batch-32.json
# After all jobs, including the last range ending at 9984
python -m swarm.v3 verify runs/main --expected "$confirm" > runs/main/replay.json
```

Rerun only the interrupted range to recover from durable evidence. An uncertain call still halts that job. Preserve lost games, record incidents, diagnose the transport and establish that the backend remains comparable before any further collection. Completing other registered ranges after an irrecoverable loss can tighten missing-outcome bounds. It cannot restore eligibility for the complete-data analysis.

For the separate descriptive timing register use `--phase timing --clock seconds --horizon "$SECONDS_LIMIT" --previous runs/pilot --previous-sha "$pilot"` on a new directory, with an independently calibrated integer limit. Prepare both registers before seeing the associated round outcomes. The paired register reuses the parent draw, including cell order, with a distinct clock commitment.

## Audit and recovery

* The [register](../../swarm/v3/register.py) generates a random private release root unless a demo seed is specified. Addressed HMAC draws separate fractures, assignments, presentation, sampling and contention. Common actor/opportunity seeds hold through condition differences without consuming a shared random stream. The order of commands shared across cells depends on their names and those seeds. Changing the recipients alone cannot reorder the commands. Geometry retries only declared candidate rejections up to 256 attempts. A true geometric invariant failure aborts. The register binds rejected attempts, accepted puzzle digests, normalized asset, seats, graph edges, game order, privileged witness, code and dependency versions. Preserve the checkout, lock file, runtime and private register. Release keys only after collection closes.
* The [public exclusion list](../../swarm/v3/historical.json) covers 471 development grids, including 12 measurement-control fractures and two solo prototypes. Solo admission also excludes the benchmark grid. Each later round study inherits earlier exclusions and adds its parent grids. Timing reuses the exact parent assignments intentionally. Record additional private development and failed-release grids independently. The design check runs before publishing the commitment and again on load. It checks the protocol, sample, qualification summaries and, for confirmation, the pilot records and sizing decision. Keep the underlying logs and independent commitments. Replay older registers with their original checkout.
* Integer-grid clipping uses exact homogeneous intersections and signed volumes. Non-transverse cuts through an existing vertex are a logged rejection. Interface moments and perimeters are calculated at decimal precision 64 before binary64 storage. Public and private readings share a fixed noise draw. [Development certification](../../swarm/v3/certify.py) checks the asset, fixtures, sensor and a hidden constructive solution. A solution under perfect information says nothing about discoverability.
* If preparation stops after saving its design, use `python -m swarm.v3 resume DIRECTORY --processes 4`. The design checksum is saved first. Resume checks source and input identities and preserves each committed draw. For execution rerun the same `run` command with the original commitment. Retain the full directory including SQLite WAL files. Use a single writer on a trusted local filesystem supporting durable SQLite transactions, hard links and directory synchronization.
* Before any new inference within a decision batch the native adapter renders and tokenizes **every pending view**. It refuses overflow before dispatch. Once a generation intent is durable, an interrupted or ambiguous call cannot be retried. Only retained replies may complete that decision. A valid bad choice counts, including truncation at the output cap. A transport failure is missing evidence.
* The [journal](../../swarm/v3/journal.py) binds ordered private prompts, responses, frame commits and final score to the registered game. A complete database header is published before the game start marker. If a final report exists, it precludes redispatch. A missing per-game result can be reconstructed only after matching a retained report to the sealed journal. The physical chain includes host timing and arrival order. The semantic digest excludes those variations. Save commitments, per-game seals and results independently. A local hash cannot protect against an operator replacing all copies. Offline replay reconstructs views, schema, reply parsing, state transitions, witnesses on request and final outcomes without calling the server. It cannot independently attest a tokenizer, running binary or hardware.
* The [second reducer](../../swarm/v3/audit.py) checks claims, ownership, card permissions, notices, observation boundaries, motion timing and scoring. It shares the RNG primitives, sensor and motion planner. Do not describe this as a wholly independent implementation of geometry or physics. Check convergence on other platforms before mixing workers.
* Use `verify` even for interrupted runs. It returns nonzero with missing game IDs and, for full blocks, bounds over every unknown binary outcome. No complete-data intervals appear when any primary outcome is missing. A corrupt assignment register or changed source blocks analysis altogether. Missing primary data never become losses. Missing secondary data block the affected analysis.

### Method and cost references

The simultaneous decision boundary follows [PettingZoo's parallel interface](https://github.com/Farama-Foundation/PettingZoo/blob/master/docs/api/parallel.md). The distinction between player error and failed evaluation follows [Inspect's scoring policy](https://github.com/UKGovernmentBEIS/inspect_ai/blob/main/docs/scoring-policy.qmd). [Google ADK evaluation](https://github.com/google/adk-docs/blob/main/docs/evaluate/index.md) motivates checking trajectories as well as final outcomes. The experimental unit and matched allocation follow [OpenIntro's design discussion](https://github.com/OpenIntroStat/ims/blob/main/data-design.qmd). Implementation details draw on [Python 3.13 SQLite transactions](https://github.com/python/cpython/blob/3.13/Doc/library/sqlite3.rst) and the [pinned llama.cpp server](https://github.com/ggml-org/llama.cpp/blob/b13331/tools/server/README.md). The scientific choices and thresholds are project decisions.

The [power note](power.md) supersedes the early coarse-only planning rule. Even one sustained decision per second would take up to 156 days for pilot and robust confirmation. A single unrecoverable call can prevent a complete-data analysis. Measure service reliability and disk consumption on the actual deployment. Before a full commitment demonstrate durable idempotent recovery on that deployment or explicitly accept the risk of obtaining only bounds. The present local llama.cpp adapter conservatively blocks uncertain calls. It does not supply backend idempotency.
