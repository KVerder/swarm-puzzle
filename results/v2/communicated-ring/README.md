# Mistral with privately held pieces

Both groups completed ten trials in 23 min 22 s of compute, including the two final renders. Both final vases had 0 of 27 loose pieces attached and undefined solve times. Each final recorded 130 decisions and 0.65 seconds on the puzzle clock before admission closed. The two groups saw the same ten distinct archived fractures, starting arrangements and ten-agent ring. Only the strategy condition carried the agent's own notebook. The original ring study used different decision windows, cache settings, summary lengths and a different comparison metric, so between-study differences cannot isolate the effect of inventory visibility. [Run configuration](run-config.json) · [Final 3D replays](index.html)

| Across ten iterations | Strategy memory | No prior memory |
|---|---:|---:|
| Decisions | 406 | 465 |
| Comparison requests, including reminders | 338 | 390 |
| Distinct comparison requests | 161 | 205 |
| Recipient decisions with an incoming comparison request | 236 | 299 |
| Completed helper comparisons | 0 | 0 |
| Completed independent physical inspections | 9 | 10 |
| Sibling pairs inspected | 0 | 0 |
| Explicitly tagged forward sends | 2 | 3 |
| Tagged forwards repeating an original face ID | 0 | 0 |
| Exact snap attempts | 0 | 0 |
| Model tokens, including planning and reflection | 1,874,194 | 1,634,639 |

All 200 opening observations contained empty neighbour reports. Across all 871 decision packets, the audit traced the reported remote identifiers to earlier deliveries and checked the comparison target choices exposed by the reply schema. The five tagged forwards included two verbatim forwards of collaboration messages. Untagged paraphrases can also carry information. A forward tag alone says nothing about whether the content was preserved. All 19 physical inspections returned the shard to its starting pose. Each inspection tested a non-sibling pair. Every clean and noisy reading was below 0.8. Neither group attempted placement, so the wrong-snap rate and recovery rate have zero denominators. [Disclosure, relay and search audit](discovery-audit.json) · [Independent motion audit](assembly-audit.json)

The two final clips show an unchanged arrangement because the only selected actions were requests, collaboration proposals and messaging. Every final strategy-memory decision included a snap action in its reply schema. On 106 turns acceptance was also available, and those agents instead chose 95 outgoing comparison requests, 10 collaboration requests and one message. The shared simulated cutoff time measures communication work. The primary endpoint is a completed assembly. [Scores and token ledger](scores.csv) · [Model prompt audit](prompt-audit.json)

All 20 trials replayed to their recorded states, and all 400 plan/reflection entries are archived. Ollama shortened 29 pre-trial planning inputs in the strategy group in iterations 6–10, including all ten final plans. The controller stored the full notebook and sent it, but those agents could only condition on the portion retained in context. All decision and strategy outputs ended naturally. This cohort used fixed condition order and one ring, so it does not estimate a topology effect. [Context audit](context-audit.json) · [Matched replay](paired-replay.json) · [Raw trial and strategy archive](trial-logs.tar.gz)

## The archived 0.8 threshold

In the earlier scripted control there were 209 non-sibling measurements below 0.8 and 27 sibling measurements above 0.8. The largest reported non-sibling score was 0.6118 (clean 0.5400), and the smallest reported sibling score was 0.9081 (clean 0.9997). Both categories therefore existed. Comparing the clean and noisy reading for the same pair, all 236 preserved their category. The scripted controller then made 27 correct snaps. [Archived control measurements](../complement-check/baseline-10.jsonl.gz)
