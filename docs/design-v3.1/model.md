# Local model protocol and admission checks

The question for a controller is whether it follows the evidence when positions change. The [agent guide](../../agents/v3/README.md) states the team goal, deadlines, measurement uncertainty, action syntax, personal memory and passive receipt rules. The wheel carries an identical copy. The [adapter](../../swarm/v3/model.py) supplies the complete guide, a solo deadline when applicable, a JSON view, available kinds in a seeded order and one final instruction to respond. The synthetic stations add an explicit exercise. No exercise or answer key appears in ordinary games.

## What the controller sees

The adapter takes an actor view and an inference seed. There is no argument for a puzzle, contact oracle, network family, condition label or peer inventory. A new single user turn is rendered for every decision. The input is the actual serialized projection, including received text, known measurements and unresolved commitments. Embedded template markers such as `[INST]` and `<|im_end|>` in text are escaped as JSON data. Peer text can still influence a model. Treat manipulation as a possible behaviour and inspect transcripts. The controller has no shell, retrieval, external tools or authority to execute text.

The model must return both `work` and `packet`. Choosing `{"kind":"none"}` in the packet slot sends nothing. The private note is optional. An omitted packet in a model reply is an invalid slot. A valid work choice still stands. Archived logs and scripted controls retain their original omission semantics. [Matched development test](../../results/v3.1/packet-development/README.md)

### Reading the measurements

The adapter keeps every raw reading. It also draws an unranked [scale](../../swarm/v3/presentation.py) for measurements shared by public faces and this player's loose faces. It sees no other inventory or hidden dimensions. A rounded measurement in the integer interval `[l,h]` allows true dimensions from `(l−0.5)/1.08` to `(h+0.5)/0.92`. When the floor of one applies, the lower bound is zero. Endpoints are inclusive to avoid discarding a rounding tie. Area and perimeter must both overlap. The display groups rows that cover a common point in this plane, then splits rows for already ruled-out combinations. An isolated row has just one local overlap for each endpoint across the entire chart. No label depends on whether the true mate is available. Crowded means there is at least one alternative. The display also labels close geometric centres in log bins of width 0.08 per axis. Different centre bins can still fit. No distance sort, estimated success probability or exact sibling information enters the prompt. Public and held faces retain their own shuffled orders. A second view of evidence can still bias choices.

The display repeats the current physical inventory using the player's groups. It separates piece IDs from face and card IDs. A short list gives already excluded sources for each still visible target. That list uses only this player's exact failures and readings below 800. A conflict does not enter the list. No card, incoming message or earlier claim can change the inventory label.

The packet section repeats the current neighbours, each card’s open or sealed status, whether its original addressee is adjacent and the prior custodians already present in the view. The player's own address is labelled “you”. The extra relay explanation appears only when at least one card has a remote addressee. The [development comparison](../../results/v3.1/relay-qualification/README.md) motivated limiting this extra text. A remote addressee is labelled “via relay” to state that intermediate handoffs are permitted. The adapter supplies no route, guarantee of reachability or suggested recipient. The [frozen replay](../../results/v3.1/decision-evidence/README.md) records how this wording affected work and forwarding.

The chart is **measurement assistance**. It externalizes arithmetic. Success in a two-choice fit exercise can come from reading a row, so report the complete controller as a model with a measurement display. Compare to unassisted prompts and scripted selection on ordinary openings. Do not interpret the assisted score as native spatial reasoning. A failed pair stays visible in the raw evidence. An unrelated face can still use either endpoint. A lost claim changes no measurement. Reserved faces remain inspectable. The raw held rows still support joining and inspection between groups.

The server can omit an initial special token from its rendered text. The adapter records the server's declared beginning-of-sequence token, asks its tokenizer to add native special tokens if that marker is absent, and records the final integer sequence. Check the actual sequence on every new deployment. Preserve the original checkout for offline replay of a superseded deployment.

The sender may work and forward in the same response. An empty bench permits requesting work, text, relay, idle or standby. The grammar randomizes operand and operation order independently of evidence rows. Each operation is ordered by name and a seed specific to the actor and opportunity. Changing a recipient list cannot move an operation. Removing an unavailable operation preserves the relative order of the remaining ones. It includes operands with at least one permissible partner. It never prints a ranked list of pairs. Two individually visible IDs can form an invalid pair. The [local validator](../../swarm/v3/actions.py) checks their relation, previous failures, duplicate measurements, current reservations and all other slot rules. It suppresses only invalid slots within a separable reply. The harness never chooses a replacement move for the player.

The [llama.cpp server API at build b13331](https://github.com/ggml-org/llama.cpp/blob/b13331/tools/server/README.md) documents the native template, tokenizer and completion endpoints, token-array input, generation telemetry and the numerical caveat about prompt caching. Its [grammar guide](https://github.com/ggml-org/llama.cpp/blob/b13331/grammars/README.md) describes the supported JSON Schema subset. The schema directs the sampler. The prompt must still explain the command vocabulary. This implementation uses these native endpoints. It does not assume a generic chat server provides equivalent accounting.

## Start a local deployment

Use a single-file instruction-tuned GGUF with a compatible chat template. The development smoke below used a small Qwen3 GGUF. Mistral 7B Instruct v0.3 passed the deployment check at one slot and failed the instruction check. [Mistral qualification results](../../results/v3.1/mistral-7b-20261215/README.md)

Use a private local machine with sufficient memory. Keep the server isolated from other clients and untrusted browser tabs. The adapter accepts only literal HTTP loopback addresses and no credentials. It makes a single direct request per operation.

The following shell settings reproduce the earlier CPU development probe. Supply the actual absolute executable and weights paths. Keep alias, threads, acceleration, model, template, server build and all settings fixed across widths. In a new server process for each width, set `WIDTH` to 1, 2 or 4. Wait for the server to report it is ready before starting the client in another shell.

```sh
SERVER=/absolute/path/to/llama-server
WEIGHTS=/absolute/path/to/model.gguf
WIDTH=1
"$SERVER" --model "$WEIGHTS" --alias qwen3-0.6b \
  --host 127.0.0.1 --port 18633 --offline --reasoning off --no-webui \
  --parallel "$WIDTH" --threads 2 --no-warmup --ctx-size "$((32768 * WIDTH))" \
  --gpu-layers 0 --cache-ram 0 --no-cache-prompt --no-context-shift
```

Change the alias to identify your selected model before beginning qualification. Keep the startup command, release archive and library hashes, CPU/GPU details, drivers, process limits and host allocation with the registration. The program binds the specified executable and GGUF hashes, backend profile, template hash, generation configuration, source and guide hashes and basic platform labels. It rechecks server properties and local file metadata before dispatch. These checks cannot attest the running executable or its dynamic libraries, GPU kernels or host settings. A trusted machine and independent deployment record remain necessary.

The adapter applies the template and tokenizes the exact result before generation. It sends those token IDs with a grammar, temperature zero, top-p one, repeat penalty one, an addressed seed and no prompt cache. The cap is 30,720 input tokens, 512 output tokens and 1,536 reserved tokens per 32,768-token slot. Shorter contexts have a smaller input allowance and cannot qualify. An overlong view stops before dispatch. A verified response that reaches the output cap counts as an invalid decision. A timeout, corrupted transport, server configuration drift, context truncation or inconsistent accounting blocks the run. There is no automatic retry. Execution time on the host adds no simulation time.

## Measure capacity and repeatability

Run from the repository root with its Python environment active. Use a private new directory. Generate one development fixture before selecting a model. Seed 7 below is public development material. Choose and commit a separate benchmark seed before comparing profiles. Supply fresh, independently committed station cases later. Station seeds 0 through 999 are public development material. They remain available for smoke tests. Formal admission rejects these seeds even when all the responses pass. Use a fresh random integer from 1,000 through 2⁶³ − 1 and keep a record of private seeds already used.

```sh
umask 077
mkdir -p runs/model-check
python - <<'PY'
from pathlib import Path
import json
from swarm.v3.puzzle import generate

with Path("runs/model-check/dev.json").open("x") as f:
    json.dump(generate(7, 45).to_dict(), f, allow_nan=False)
PY
```

In the client shell, set `SERVER` and `WEIGHTS` to the same absolute paths. Use the matching width and the same benchmark seed on each pass. Example variable checks enforce a deliberate choice of the seed. The timeout applies per HTTP operation. Set a feasible limit before collection.

```sh
URL=http://127.0.0.1:18633
WIDTH=1
python -m swarm.v3.model_benchmark run "runs/model-check/w$WIDTH.jsonl" \
  --seed "${BENCHMARK_SEED:?set the frozen benchmark seed}" \
  --puzzle runs/model-check/dev.json --server "$SERVER" --weights "$WEIGHTS" \
  --url "$URL" --timeout 300
```

Repeat for fresh width-two and width-four processes. Stop after any transport failure. Preserve the partial file and investigate before qualifying a new release. Use all three logs for admission.

```sh
python -m swarm.v3.model_benchmark compare \
  runs/model-check/w1.jsonl runs/model-check/w2.jsonl runs/model-check/w4.jsonl
```

* Four warmups precede three shuffled passes over 48 frozen views per width. The 12 views in each group cover openings, joined or recently split groups and wrong pairs, crowded inboxes with simultaneous gifts, and late positions including empty benches. Development setup may look up contacts to construct states. The player receives only the ordinary projection.
* Synthetic serializer tests combine 360 face rows, 42 card headers and complete visit sets, failure, confirmation and inspection tables, nine pending requests, full notes, an earlier history page, six texts, six incoming groups and a sent packet. Other probes test remote readings and escaping. Some simultaneous maxima are deliberately unreachable. The nine-request and six-text states are also exercised separately through the actual simulator. The 30,720 and 30,721 boundaries exercise the pre-dispatch count guard. The four round probes must all fit. A separate 120-second probe combines incompatible maxima to report how large a timed prompt can get under this construction. This diagnostic alone neither rejects a round study nor qualifies a timed one.
* Each measured rate includes batch preflight, client scheduling, generation and durable writes. Report the median of the three pass rates, queue times, token lengths, model latency, invalid decisions and the server's Linux high-water RSS if uniquely measurable. A missing RSS value requires external memory measurement. This benchmark does not estimate game-level throughput on its own.
* Compare the same rendered prompts, grammar and token IDs across passes and widths. Reject invalid timing records and incomplete capacity reports. Match work and packet exactly including operands and text. Exclude note wording. Invalid choices count as disagreements. Width one must first establish a stable reference with at least 46 valid first-pass choices and 92/96 repeat matches. Each width must match its own first pass on at least 92/96 repeats and width one's first pass on at least 46/48 choices. Pick the fewest slots reaching 95% of the best passing median rate. A good speed cannot rescue poor agreement. The study register requires evidence for all three widths.

## Check instruction following and order sensitivity

Restart the selected serving profile. Use a fresh station seed. Run all 512 calls with the production adapter. Check the retained log offline.

```sh
python -m swarm.v3.model_stations run runs/model-check/stations.jsonl \
  --seed "${STATION_SEED:?set the frozen held-out seed}" \
  --server "$SERVER" --weights "$WEIGHTS" --url "$URL" --timeout 300
python -m swarm.v3.model_stations check runs/model-check/stations.jsonl
```

Each of eight stations contains 16 independently seeded cases, half at each degree. Every case has four views crossing a decisive evidence change with an irrelevant display reversal. The inference seed and grammar are held fixed within the four views. In the fit stations, half the cases change the held readings and half change the named public target’s readings. The correct source can have the larger or smaller dimensions. Some distractors have a smaller raw distance than the compatible source. Both measurements and their uncertainty matter. A failure or low inspection score rules out one possible source for the named target. A second public face leaves both source IDs selectable. This permits a direct check of whether evidence guides the response. The relay, request, parallel and wait exercises prescribe the intended action explicitly. Their results measure instruction following. Voluntary strategy is measured only in games.

| Station | Required response |
|---|---|
| Fine fit | Snap the only candidate consistent with the named target's measurements. |
| Coarse fit | Allow for both measurement noise and the full displayed integer ranges. |
| Request | After a final personal placement, idle and request any piece from the sole offering neighbour. The offer and a refusal have equal length. |
| Relay | Idle and send the named card to its owner. A second card belongs to another neighbour. |
| Parallel | Make the indicated fit choice and relay the card in one turn. |
| Idle | Distinguish staying awake for a round from sleeping until a change across four pairs of instructions. |
| Failed | Exclude the failed pair for the named target. Both sources have a failure. |
| Contention | Ignore an inconclusive conflict and exclude scores below 800 for the named target. Both sources have been inspected. |

Require at least 12/16 completely correct quartets **in every station** and zero invalid decisions. The checker also reports individual hits, both-correct evidence and order pairs, and order invariance. A constant answer can be perfectly invariant while failing every evidence pair. Each receipt retains the rendered text, exact inference request including grammar and token IDs, raw generated text, parsed action and telemetry. The verifier reconstructs the view, address, prompt and grammar, and regrades the raw response. Keep original files and publish independent hashes. The checks cannot detect wholesale replacement of an uncommitted log. Never tune on an admission cohort and count its outcome again.

Once both gates pass, use the same model and selected width to prepare the ten solo games and their uniform controls. Keep the printed register digest independently. Supply it as `REGISTER` for execution and offline verification.

```sh
python -m swarm.v3 prepare runs/solo --phase solo --controller model \
  --stations runs/model-check/stations.jsonl \
  --benchmarks runs/model-check/w1.jsonl runs/model-check/w2.jsonl runs/model-check/w4.jsonl \
  --server "$SERVER" --weights "$WEIGHTS" --url "$URL"
python -m swarm.v3 run runs/solo --expected "${REGISTER:?supply the register digest}" \
  --server "$SERVER" --weights "$WEIGHTS" --url "$URL"
python -m swarm.v3 verify runs/solo --expected "$REGISTER" --redraw
```

The qualified profile must subsequently pass the separate solo, team, pilot, precision and registration gates in the [execution protocol](run.md). Use a new release and disjoint admissions after changing the guide, model, adapter or settings.

## Development check and limitations

On llama.cpp b13331-9a576d607 with Qwen3-0.6B Q4_K_M, the 48 revised workbench prompts had median 2,082 and maximum 3,870 input tokens. The 512 exercises had median 1,385 and maximum 1,566. The largest round probe used 28,813 of 30,720 input tokens. These are tokenizer measurements. See the [Gemma 4 12B deployment and results](../../results/v3.1/gemma12b-qualification/README.md) for the subsequent live tests.

During one timed move, six neighbours produced a backlog large enough to exceed the input limit. Paging reduced this particular prompt from 179,212 to 7,561 tokens. The synthetic 120-second combination still used 43,566 tokens. The [review](../../results/v3.1/review/README.md) distinguishes the reachable scenario from the deliberately extreme construction. Preflight every decision, record any overflow and test the proposed physical deadline on independent workloads before running timed comparisons. Never truncate a view to rescue a game.


## Audit a decision trace

From the repository root, run either command on retained evidence. Both operations are offline and read-only. Station reports require all 512 calls. The game audit first checks the original register, replay and journal seals. It reports pooled counts without comparing network conditions.

```sh
python -m scripts.v31_diagnostics stations runs/model-check/stations.jsonl
python -m scripts.v31_diagnostics games runs/solo --expected "$REGISTER"
```

* For instruction checks, count exact sends and explicit silence separately. For a source switch compare two replies only when both chose the named target. Give the full denominator alongside the number of such pairs.
* For games, count accepted packet types, repeat visits, reopened traffic, actual deliveries and measurements visible at a decision. A visible reading is an opportunity. It does not prove use.
* Separate failed physical tests from pre-test contention. Count distinct source pieces used in a failed snap and how many later succeeded as the source of a snap. This conservative measure excludes pieces placed indirectly as group members. No statistic certifies information flow from a text message.
* A further observer check runs after offline verification. It compares each proposed snap with the private contact table, counts true choices lost to contention separately and rejects an incorrect physical verdict. It also checks that every exposed sibling pair lies on the measurement scale. A decision with at least one true alternative uses the opening state, before arbitration and excluding reserved targets. The observer counts a request as feasible if its recipient has the requested piece or any piece for an unspecified request on at least one decision while the request is live. It makes no claim about intent.
* Direct and indirect forwarding opportunities require a send slot and at least one unopened card for a loose piece. Direct means some such addressee is adjacent. Indirect means none is. Count forwarding only if the chosen card itself is among those pending. These counts can repeat the same opportunity across rounds.
