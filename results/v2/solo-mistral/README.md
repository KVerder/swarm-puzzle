# Single-agent diagnostic

The solo agent owned every loose shard on archived fracture 10. Its bench showed 149 held faces and 15 open vase faces. It could compare a pair, snap directly, join loose pieces and keep a private note. It had no neighbours. Each call used Ollama `mistral:latest`, digest `6577803aa9a0`, 7,248,023,552 parameters, Q4_K_M weights. The isolated inference service could see the model store. The project and the verifier's sibling file were outside its mount namespace.

| Controller | Distinct held-to-vase pairs inspected | Fits | Snap attempts | Placed | Simulated solve time |
|---|---:|---:|---:|---:|---:|
| Mistral | 1 | 350 | 0 | 0/27 | Unsolved |
| Scripted observable controller | 279 | 279 | 27 | 27/27 | 288.028 s |

The scripted controller ranks public area and perimeter estimates, compares untested pairs, and snaps on a high reading. It has a prewritten search policy. It uses the same environment but bypasses model prompting, decoding and action parsing.

The model trial consumed 1,765,142 tokens and 526.852 real seconds through reflection. Its 126.677 seconds of puzzle activity all came from comparing the same faces. The original process reached its 598-second limit during rendering. The published 1,800-frame replay was regenerated offline from the complete scored log at 60 fps.

[Single Mistral replay](final-trial.mp4) · [Scripted assembly replay](scripted-control.mp4) · [Scored model audit](diagnostic-audit.json) · [Model prompts, replies and strategy notebook](trial-log.tar.gz) · [Scripted action log](baseline-10.jsonl.gz) · [Filesystem isolation](isolation.json)

## Where the choice repeated

On every decision the runner recorded two chat messages, the rules and a fresh JSON observation. It received 350 independent Ollama completions. Each raw completion requested `fit("0.0","4.0")`; parsing, scheduling and measurement preserved that choice. Each subsequent prompt carried the zero reading in the private evidence ledger. The most recent twenty events eventually all described the same comparison. No decision contained a private note. The 4,426–5,002 input tokens per decision were within the configured 16,384-token context. The model's decision calls used temperature zero and seed 42.

The first rows in the held and open-vase tables were the selected faces. Their area/perimeter estimates were 9.6/21 and 30/38. By the scripted solver's public size-mismatch measure, this pair ranked 1,264th of 2,235. The independent verifier counted 15 correct direct placements among those 2,235 initial pairs. There were also legal loose-to-loose comparisons. The selected pair's clean visual score was 0.00000326; bounded noise and clipping produced the reported zero. Same-agent repeat readings are stable by design. There was nothing to learn by remeasuring this pair. Reversing the public inventory rows alone or the structured face enumerations alone reproduced the identical action on turn two. [Order probes](order-probes.json.gz)

The model's plan explicitly described searching and then snapping. Its post-trial notebook claimed a snap attempt and reported 60 fits. The reflection input actually contained 350 zero-result fits, all 350 observed completions, and the 0/27 score. Notebook content is evidence of what the model wrote, independent of what it did.

### One-decision interventions

On the second saved decision each of the five temperature-0.7 samples (seeds 42–46) chose the same pair. So did adding explicit progress counts, representing the prior action as an assistant turn, reminding the model that an untested pair could provide evidence, reversing the action branches, and replacing the recorded zero with a synthetic 0.99 in both visible result fields. Removing the action grammar yielded a 5,432-token object echoing observation fields and no action. At turn 101 the unchanged and reversed-branch probes again repeated the pair. The grammar-free request at turn 101 hit the 60-second timeout, ending this probe batch. These are single-step interventions on saved prompts. The synthetic reading was never used in a scored game. [Archived requests and replies](exploration-probes.jsonl.gz)
