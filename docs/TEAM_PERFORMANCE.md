# Team simulation performance and validation

Measure simulated time, elapsed gameplay, model service time and offline verification separately.
A faster host must preserve physical events under fixed proposals. A wall-budget experiment
measures a different outcome because extra throughput can increase decision opportunities.

## Scripted check

The following command expects the public and owner-only private directories prepared in
[the matched study instructions](TEAM_HARNESS.md). Use 45 shards and seed base 119000 for
the comparison below. Run from the repository root with the locked environment activated.

```sh
export OPENBLAS_NUM_THREADS=1 PYTHONPATH=.
time python -m scripts.network_study "$PUBLIC" "$PRIVATE" runs/block-rev3 \
  --agents 14 --policy dimensions --blocks 1 --seed 0 --proposals 183
time python -m scripts.network_study "$PUBLIC" "$PRIVATE" runs/block-rev3 --verify
```

The first command already includes an independent replay. The second repeats verification.
The initial run on a four-core cloud allocation took about 61 seconds including interpreter
startup. An earlier in-process baseline at 29d4388 took about 219 seconds for play and
analysis using the former first-row controller. Both used nearest public dimensions and
the same proposal allowance. Under concurrent test load those times are indicative.
All 2,196 proposals across 12 cells yielded matching physical schedules, measurements,
rejections and completions. Each cell attached one of 42 pieces in 7.297 simulated seconds.
The full observation digests change because the interface changed.

The boundary cache holds at most 32,768 noise-free scores from one validated fracture.
It resets when the public digest or private geometry changes. Each actor's noise is
applied separately. The study enables reuse for scripted fixed-exposure blocks, keeps
live and wall-only play cold, and creates an independent cache for replay. A control
that makes different comparisons across topologies will see fewer cache hits.

The code separates the two coordinates of point-to-segment projections. The regression
test compares against the original broadcasting expression for 1,000 float32 and float64
inputs including tied and degenerate segments. See the [NumPy broadcasting discussion](https://github.com/numpy/numpy/blob/main/doc/source/user/basics.broadcasting.rst#L284-L305)
and [Python's caching guidance](https://github.com/python/cpython/blob/3.13/Doc/library/functools.rst#L227-L238).

## Frozen model benchmark

Use one revision 3 trial log and a separately started, isolated local Ollama service
containing the pinned Mistral model. The command sends public player observations to the
selected model host. It never sends private answer files or runs any physical actions.

```sh
python -m scripts.benchmark_team runs/block-rev3/cell-0000/trial.jsonl runs/bench-slots1 \
  --host http://127.0.0.1:11438 --count 12 --repeats 3
```

For each repetition, the benchmark varies client workers across 1, 2 and 4 in seeded
order. Each width gets four warmup calls and then the same workload. Defaults issue 144
calls per invocation. Set OLLAMA_NUM_PARALLEL on the **server** before launch and
repeat in fresh directories with 1, 2 and 4 slots where the model fits in memory.
For normal workbench experiments the optional SWARM_OLLAMA_SLOTS override selects
1, 2 or 4 slots for the isolated server. The benchmark does not start or reconfigure a
server. Keep the server log to verify the actual slot count. Client concurrency, server
capacity and context memory have different meanings in the [Ollama FAQ](https://github.com/ollama/ollama/blob/main/docs/faq.mdx#L370-L385).

Check the workload hash, server version, model digest, context and model residence.
Compare valid decisions per second, p95 client latency, cached prompt tokens, failures
and action mix. calls.jsonl contains attempts and responses. benchmark.jsonl summarizes
each measured batch. Missing metrics are null. The [Ollama API](https://github.com/ollama/ollama/blob/main/docs/api.md#L98-L107)
reports durations in nanoseconds. Summed prompt evaluation and generation can overlap.
Use measured wall time for throughput. The resident memory sample is taken after each
batch and does not estimate peak use. A frozen workload cannot establish solving ability.

## Behaviour gate

Re-run the [competence pilot](../results/v2/validity-pilot/README.md) in a fresh directory.
Begin with 1x10 and 2x20. Report correct additions per 100 proposals, distinct inspections,
exact placement attempts, rejections, model failures and elapsed seconds. Compare only
eligible paired fractures with matching settings and seeds. Separate unfinished games
from failed or censored runs. The report retains these distinctions in its matched
comparison. The controls use different orderings in revision 3.

Use the [shared budget example](https://github.com/anthropics/anthropic-cookbook/blob/main/patterns/agents/latency_multi_agent.ipynb)
and [agent engineering guidance](https://github.com/huggingface/smolagents/blob/main/docs/source/en/tutorials/building_good_agents.md)
as design references. Measure whether agents act on the new information. An agent can
still alternate between two views, send new requests or spend its allowance quoting.
Keep the original traces, compare fresh matched games and apply the pilot's progression
criterion before making topology claims.
