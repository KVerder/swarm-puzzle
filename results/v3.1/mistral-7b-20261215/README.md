# Mistral 7B Instruct v0.3 qualification

**Stopped at the instruction check on 15 December 2026.** Mistral passed the deployment check at one concurrent request. It then passed zero of eight instruction tests. Only 2 of 128 cases were fully correct. The protocol requires 12 of 16 fully correct cases in each test and zero invalid decisions. The solo and network studies require a qualified controller. [Protocol](../../../docs/design-v3.1/model.md) · [Verified measurements and receipt hashes](report.json)

## Scripted verification

At [280f126](https://github.com/KVerder/swarm-puzzle/commit/280f1260572506f9c92f49402d75c3cbc488a888), the sole change since the reviewed code at `5113cae` was the handoff document. Both archived model replays and all 376 V3 tests passed with the locked Python 3.13.13 environment. The relay script on seed 315031 produced four games with 1,339 decisions, zero invalid choices and zero missing outcomes. Offline verification with `--redraw` regenerated the same report byte for byte. [Restart steps](../../../docs/design-v3.1/handoff.md) · [Replay test](../../../tests/test_v3_live_archive.py)

The script attached 32, 34, 41 and 41 of 42 loose shards by round 24 in the order random degree four, modular four, modular six and random six. All four games shared one fracture. This is a software check with one independent block.

## Throughput and repeatability

The native llama.cpp server bundled with Ollama reported build `b1-39febd2ad`. It served the local Mistral-7B-Instruct-v0.3 GGUF directly through loopback. The Q4_K_M weights occupied 4,372,811,712 bytes. The host had a Ryzen 5 9600X, 30 GiB of usable RAM and an RTX 3080 with 10 GiB of VRAM. Each fresh server used six threads, GPU offload, flash attention and Q4_0 key and value caches to fit 32,768 tokens per slot at every width. The result applies to this deployment. [Server settings, library and model hashes](report.json)

Each width ran four warmups and three shuffled passes over the same 48 fixed observations. The reference column compares each first pass with width one's first pass. The repeats column compares the next two passes with each width's own first pass. Invalid commands count as disagreements. Admission requires at least 46 reference matches and 92 repeat matches. [Benchmark implementation](../../../swarm/v3/model_benchmark.py)

| Concurrent requests | Median decisions/s | Median inference s | Median queue s | Reference /48 | Repeats /96 | Invalid /144 | GPU used at startup, MiB |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1.284 | 0.688 | 18.13 | 46 | 92 | 6 | 5,728 |
| 2 | 1.347 | 1.468 | 17.00 | 30 | 64 | 5 | 7,008 |
| 4 | 1.349 | 2.917 | 16.73 | 26 | 50 | 6 | 9,568 |

The queue times measure waiting behind other calls in a batch of 48. Server scheduling does not spend simulated time. The largest round stress prompt used 29,672 of 30,720 allowed input tokens. The separate synthetic 120-second stress prompt required 45,559. The adapter rejected it before generation. Timed play requires separate calibration. [Capacity checks](../../../swarm/v3/model_benchmark.py)

On the first single-slot pass Mistral proposed 36 snaps. Two retried exact failures and the validator blocked them. Of the 34 legal proposals, all had a dimensionally compatible choice available, seven selected one, and just one selected an actual sibling. A sibling was available on 31 of those 34 views. On the same 34 observations the scripted dimension matcher selected five siblings and first-pair selection found one. These are frozen choices without subsequent actions. Compatibility allows the displayed intervals, rounding and ±8% noise. Only the offline audit used the sibling map. [Measurement check](../../../tests/test_v3_station_admission.py) · [Controllers](../../../swarm/v3/controllers.py)

## Held-out instruction check

One fresh private seed outside the development range generated 16 cases per test. Each case combines two evidence conditions with two display orders. The checker recreated and graded all 512 receipts offline. Mistral gave 155 correct answers, 287 legal but incorrect answers and 70 invalid answers. Each of the 512 intended answers passed local validation. [Case generator and scoring](../../../swarm/v3/model_stations.py) · [Receipt checks](../../../swarm/v3/receipts.py)

| Test | Correct /64 | Invalid /64 | Correct in all four views /16 |
|---|---:|---:|---:|
| Fine measurements | 31 | 0 | 0 |
| Coarse measurements | 36 | 0 | 1 |
| Request a piece | 0 | 0 | 0 |
| Forward a record | 0 | 0 | 0 |
| Snap and forward together | 0 | 0 | 0 |
| Idle or enter standby | 30 | 0 | 0 |
| Prior failed snap | 30 | 34 | 1 |
| Score after contention | 28 | 36 | 0 |

**Communication.** The rendered prompt contained the instruction and the requested packet kind on all 192 communication trials. The submitted JSON schema allowed the required recipients and cards. All 512 raw replies contained only `work` and ended normally. The same pattern held for all 444 benchmark calls, including warmups. The omission occurred before parsing. The evidence leaves open how the model, prompt and constrained decoder contributed. Silence on this deployment cannot establish a strategic preference. [Prompt and grammar](../../../swarm/v3/model.py) · [Player guide](../../../agents/v3/README.md)

**Evidence.** In the fine and coarse tests Mistral selected the instructed target in all 128 views. Changing the evidence switched the correct source in all 64 paired comparisons, yet the model switched sources only five times. Reversing the display with evidence fixed changed its choice 27 times in 64 comparisons. It retried an explicitly failed pair 34 times and proposed a pair scoring below 800 another 36 times. The validator rejected these commands before any game action. [Action validator](../../../swarm/v3/actions.py)

**Cost and retention.** The four inference sessions took 610.59 seconds including server startup and shutdown. The 512 instruction calls occupied 260.16 seconds of that time. Across all 956 calls, the adapter recorded 1,993,666 input and 16,944 output tokens. All four private receipt files together occupy 20,632,734 bytes. The report includes the hashes of those files and the locally precommitted deployment plan and station seed. The original logs, seeds and separate local commitments stay with the operator. [Aggregate evidence](report.json)

For offline review in the original environment, set `D` to the private directory containing the receipts. The station check reproduces the failed result and exits with status 1.

```sh
python -m swarm.v3.model_benchmark compare "$D/w1.jsonl" "$D/w2.jsonl" "$D/w4.jsonl"
python -m swarm.v3.model_stations check "$D/stations.jsonl"
```
