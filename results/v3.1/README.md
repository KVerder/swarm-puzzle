# V3.1 evidence and reproduction

**Full harness.** [New engineering controls](harness/README.md) and [power scenarios](power/synthetic.json) accompany the [implementation](../../docs/design-v3.1/run.md). The archive below documents the earlier feasibility instrument.

**Player development.** [Matched Mistral packet intervention](packet-development/README.md) and [measurement scales, live behaviour and scripted controls](measurement-development/README.md). [Wording sensitivity](display-sensitivity/README.md) measures work and communication on the same 84 decisions. Public development cases cannot qualify a model.

**Model admission.** The [Gemma 4 12B report](gemma12b-qualification/README.md) records the benchmark, private admission tests, solo and team behaviour. The [recovery procedure](../../docs/design-v3.1/recovery.md) includes both disconnect and unknown-reply tests. [Mistral 7B Instruct v0.3](mistral-7b-20261215/README.md) passed deployment at one slot and failed the held-out instruction check. The report includes all three concurrency measurements and hashes of the private receipts.

[Findings](../../docs/design-v3.1/README.md) · [Validation decision](../../docs/design-v3.1/02-validation.md) · [Prospective full study](../../docs/design-v3.1/04-next-study.md)

The checkout contains compact geometry tables, one row per diagnostic game, deterministic code to recover each action trace, local model replies, checksums, and separate structural and precision experiments. All fixture directories contain **private simulator truth**. Never supply those files to players. No completed case is eligible for future inference.

## Audit trail

| Decision or output | Resource |
|---|---|
| Initial development rules | [Card](../../docs/design-v3.1/01-development.md), commit `ff91adb` |
| Frozen development and validation inputs | [Manifest](fixtures/manifest.json), [generator](../../feasibility/fixtures.py), commit `8eeb54c` |
| Development search | [4,560 exploratory games aggregated by fracture and setting](screen.csv), [script](../../feasibility/screen.py). These include overlapping cases, were used for tuning and lack independent scalar replay. |
| Development analysis | [2,592 audited game rows](dev/games.csv), [summary](dev/summary.json) |
| Validation rules | [Card](../../docs/design-v3.1/02-validation.md), commit `afb6cf6` before validation |
| Validation measurements | [2,016 audited game rows](validation/games.csv), [summary](validation/summary.json) |
| Sensitivity challenge | [Card](../../docs/design-v3.1/03-robustness.md), commit `519a871` before collecting new fixtures. [Manifest](fixtures/challenge.json), [1,728 audited game rows](challenge/games.csv), [summary](challenge/summary.json) |
| Graph structure | [3,072 draws and generation proof](networks/README.md) |
| Precision planning | [200,000 synthetic pilot studies across ten scenarios](precision/README.md) |
| Local model | [80 frozen decision calls](model/README.md), [16 follow-up calls and 120 token measurements](interface/README.md) |

The 144 accepted fractures come from 80, 78 and 73 candidate seeds, respectively. The first stream accepted the same 48 tables as the original critique. Original geometry is [Antique Ceramic Vase 01](https://polyhaven.com/a/antique_ceramic_vase_01) by James Ray Cock, Poly Haven, CC0. The generator scales it to 300 mm. Volumes, coplanar patches and reciprocal dimensions are checked numerically. The geometry is approximate. Single-asset generalization is limited to the fracture and admission rules.

## Replay from a clean checkout

From the repository root use Python 3.13 and the project's locked environment. These research modules live alongside the installed package. Run with `python -m` from the checkout. The commands below make no model calls. Use a new directory for each run.

```bash
uv sync --locked
source .venv/bin/activate
export OPENBLAS_NUM_THREADS=1
out="$(mktemp -d)"
export MPLCONFIGDIR="$out/mpl"
python -m pytest -q tests/test_v31_*.py
for phase in dev validation challenge
do
    python -m feasibility.study "$phase" "$out/$phase" --workers 3
    diff -qr "$out/$phase" "results/v3.1/$phase"
done
python -m feasibility.screen "$out/screen.csv" --workers 3
cmp "$out/screen.csv" results/v3.1/screen.csv
python -m feasibility.diagnostics --challenge --plot "$out/validation.png"
python -m feasibility.precision > "$out/synthetic.json"
cmp "$out/synthetic.json" results/v3.1/precision/synthetic.json
python -m feasibility.model_probe results/v3.1/model
python -m feasibility.interface results/v3.1/interface
```

The independent scalar checker is the main cost. On this four-core cloud instance the first three audited runs took roughly 105, 88 and 182 seconds with three workers and varying background load. Each includes duplicate silent-control work across graphs and independent audit of each retained row. No clock time enters the score. Fast review of stored curves and summaries is available via `python -m pytest -q tests/test_v31_archive.py`.

Optional regeneration of the public fixture tables can require several minutes and may vary in floating-point bytes across platforms. Preserve the frozen tables and compare new runs in scratch space. A different digest is a reason to inspect geometry and versions. Do not silently substitute a regenerated input.

```bash
python -m feasibility.fixtures "$out/base" --workers 3
python -m feasibility.fixtures "$out/extra" --challenge --workers 3
for file in dev.jsonl validation.jsonl manifest.json
do
    cmp "$out/base/$file" "results/v3.1/fixtures/$file"
done
for file in challenge.jsonl challenge.json
do
    cmp "$out/extra/$file" "results/v3.1/fixtures/$file"
done
```

See the [network instructions](networks/README.md) for regenerating the structural audit. It writes its CSV in the current directory under `results/v3.1/networks/`. Use a scratch working directory and put the checkout on `PYTHONPATH` to preserve the archive. The [model instructions](model/README.md) explain how to collect fresh decisions and pin the weights, runtime and template. All original short requests were rendered and tokenized on that local server. Identical greedy model output on other hardware is not guaranteed.

## Reading the CSVs

* **Unit.** One seed denotes a single fracture, deal, reading field and set of matched graph assignments. `shared` means the policy's action trace was identical in all four graph cells and it is saved once. The 6,336 rows include shared controls, repeated versions and sensitivities. They represent 144 independent fractures under the stated randomization assumptions.
* **Versions.** Development uses initial 0.5 and revised 0.15 log units. Validation uses revised and area10. The challenge uses reference, half, area1 and area10. The screen's `both` and `area` apply a grid to both readings or only area. `one` and `two` apply severe binning to one or two pieces per seat. Its counts and `placed24` are sums over the `games` column. Graph signs were excluded from the development summaries used to choose a task.
* **Arms.** The [validation card](../../docs/design-v3.1/02-validation.md) specifies all twelve. In particular, expert means an explicit scripted matcher with ambiguity penalties and intact records. Blank strips the content. Careful uses the same matcher with no packets. Direct keeps only measurements originating next door. Blank and careful have identical work through the last round. No language model plays any of these games.
* **Time.** `trajectory` gives 36 cumulative attached counts, excluding anchors and padded after completion. `finish` is blank for failures through 36. `solved` is the round-24 binary score. `restricted` is the completion round or 24, whichever is earlier, with 24 for failures. `placed` is the round-24 count. Other event totals stop at completion or 24. `claims` counts all snap attempts. `conflicts` counts losing claims.
* **Delivery.** `packets` counts hops. `delivered` counts records reaching the addressee, including blank packets and records for pieces already placed. `available` counts intact payloads on still-loose pieces at the end of round 23 or earlier. `relay_empty` counts sends from an empty bench. `parallel` counts gifts to a recipient doing independent work, including a gift of their own. `upgraded` counts measurement upgrades through tool access.
* **Checks.** `trace_sha256` covers the deterministic list of round claims, conflict losers, winning piece IDs, packets and gifts. [The checker](../../feasibility/audit.py) separately reconstructs policy choices and physical state transitions using sets and scalar arithmetic. It shares the starting draw and graph with the simulator. A matching ledger cannot certify the mesh, model prompts or private data security of a future runtime.

To inspect a single trace without playing the entire suite, the following snippet reproduces the first validation fracture on a degree-four modular graph.

```python
import json
from feasibility.audit import audit
from feasibility.game import draw, play
from feasibility.networks import graph
from feasibility.study import ROOT, digest

fixture = json.loads((ROOT / "fixtures/validation.jsonl").read_text().splitlines()[0])
state = draw(fixture, step=0.15)
network = graph(14, 4, "modular", state.seed)
trace = []
result = play(state, network, "expert", trace)
audit(state, network, "expert", trace, result)
print(state.seed, result["finish"], digest(trace), trace[0])
```
