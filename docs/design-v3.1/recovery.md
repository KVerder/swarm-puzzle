# Recovering a single-slot rounds game

[Worker](../../scripts/v31_durable.py) · [Disconnect rehearsal](../../scripts/v31_disconnect.py) · [Journal rehearsal](../../scripts/v31_recovery_rehearsal.py) · [Protocol](run.md)

## When a game can resume

The standard coordinator saves the decision intent before calling the model. If it crashes after saving the reply, replay can already finish the round. The optional worker protects the additional interval between completion at the worker and recording the reply in the game journal. The pilot used the standard coordinator.

| Last durable state | Allowed action |
|---|---|
| No send in the journal, no worker claim | Preflight and generate once in schedule order |
| Journal send and complete worker reply | Rebuild the exact inputs, validate the original envelope and append it to the pending journal slot |
| Journal reply and no round commit | Replay the existing envelope through the reducer |
| Missing reply after a send, ambiguous backend timeout, damaged record or conflicting identity | Stop. Preserve both stores and diagnose. Never generate another answer for that decision |
| Sealed game | Replay through the usual verifier |

Use the same machine and an exclusive local directory on a filesystem with durable SQLite semantics. Keep every sidecar and all registers. The worker uses one compressed SQLite store per game under `worker/`. It claims a unique digest of register, block, cell, actor and decision number before a single generation. The request fingerprint binds the header, actor view, seed, rendered bytes, grammar and token IDs. Each saved envelope includes the raw answer, parsed reply and native telemetry, including malformed model output. A restarted coordinator only retrieves an exact match. Recovery logs the original worker generation interval in the journal. Normal journal durations also include transport and storage. Neither duration advances the game clock.

An isolated process communicates through a private pipe. Only the prepared request reaches the native inference API. Secrets and worker records never enter the prompt. This assumes trusted host software. A digest cannot detect an operator replacing every copy. A host or backend failure during generation can still lose an answer. The worker provides no idempotency inside llama.cpp. Stop after any such incident and preserve the incomplete register for the missing-outcome analysis. An independent backup of the registered design and completed seals is essential. Never combine an older worker backup and an older journal without reconciling the independently recorded dispatch history.

## Rehearse on a new fixture

Use the [qualified deployment](../../results/v3.1/gemma12b-qualification/README.md). All commands here run in the source checkout. Set `SERVER`, `WEIGHTS` and `URL` to the executable, GGUF and loopback URL. Keep the server private. The demonstration refuses an existing directory.

```bash
umask 077
backend=(--server "$SERVER" --weights "$WEIGHTS" --url "$URL" --timeout 300)
python -m scripts.v31_disconnect runs/disconnect-demo "${backend[@]}"
```

The rehearsal disconnects the coordinator after its first request goes to the worker. It waits for the worker to finish, checks that verification still reports an incomplete game, restarts with the same register, and verifies the final result with a full geometry redraw. Expect two saved replies for two decisions, one recovered. Check the isolated server log for exactly two completions. Keep this demo outside study samples.

Run a separate offline check against a complete solo cohort. This simulates a lost round commit and an answer that never reached durable storage. It calls no server.

```bash
python -m scripts.v31_recovery_rehearsal runs/v31-g4/solo --expected "$SOLO_SHA"
```

## Registered execution

Commit the worker source digest and the deployment with the registration. Use the optional runner from the **first** decision of a new study. Only one-slot model studies using simultaneous rounds are supported. Do not use both runners on the same games. The optional runner checks the ordinary register, uses the existing game and journal implementation, and prints only game seals and identifiers of recovered games. The worker implements no scoring logic.

```bash
python -m scripts.v31_durable "$DIRECTORY" --expected "$REGISTER" \
    --batch "$START" "$STOP" "${backend[@]}"
```

Run disjoint half-open block ranges in the assigned order. After interruption, wait until the old worker and backend are quiescent. Preserve the failure logs. Repeat the same command with the original independently stored digest. A missing worker receipt remains an error. Never delete a claim or substitute another game. After all batches, including any incomplete ones, run the normal full verifier offline.

```bash
python -m swarm.v3 verify "$DIRECTORY" --expected "$REGISTER" --redraw
```

The journal provides no public operation for an interrupted send. The wrapper isolates this version-specific dependency in `recover`, using the existing journal's checked append operation. Revalidate that integration and repeat the fault tests before changing the journal. [Failure tests](../../tests/test_v3_durable.py) exercise a real separate worker process, a counting server double and both storage boundaries.
