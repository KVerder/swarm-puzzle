# Frozen team decisions · 14 December 2026

A local Qwen3 0.6B model made 29 stateless choices on five inputs from a six-shard puzzle. **The model still followed display order in the two-player opening.** Choosing the first face can be reasonable. Reversing only the list while retaining the original worksheet and schema tells us whether presentation affects the choice.

| Input | Earlier wording | Revised wording | Revised wording with held faces reversed |
| --- | --- | --- | --- |
| Two-player opening | Request comparison of 0.0 with 1.1 | Request comparison of 0.0 with 1.0 | Request comparison of 5.2 with 1.0 |
| Same opening, assistance off | Request comparison of 0.0 with 1.0 | Request comparison of 0.0 with 1.0 | Request comparison of 5.2 with 1.0 |
| Solo after the failed 0.0 and 3.3 test | Snap 0.0 to 3.0 | Snap 0.0 to 3.0 | Snap 0.0 to 3.0 |
| Empty bench, full channel | Check seam | Propose 10 seconds of exclusive collaboration | No held faces |
| Empty bench, silent channel | Check seam | Check seam | No held faces |

Every command passed the original schema. Repeating the revised call and reversing the schema branches separately reproduced the same choice on all five inputs. Omitting the latest result while keeping the full history made no difference in the three positions with completed actions. The exclusive proposal could delay placement if accepted. We did not execute these decisions or measure a solve rate.

## Method and limits

[Positions](positions.jsonl) are reconstructed player observations from earlier sandbox trials, adapted to the current legal menu, public progress and private last receipt. The opening inputs share a physical state. The assistance-off variant replaces the worksheet plan with a short private plan. Compare wording and order within each input. The previous-wording condition receives the same revised score and observation as the current condition. The [choices](choices.jsonl) include the two baseline orders wherever held faces are available. These five inputs cannot establish a model preference rate or a network effect.

The local Ollama model used digest `92e0900f4fe0db1b576e303bf13b126f111466757b82634c877d497f639cab1e`, temperature zero and the stored seed. The following command exercises one case with the same model alias and generation settings. Each input's `decision_id` selects its variants.

```sh
python -m scripts.probe_team_brief results/v2/team-brief-probe/positions.jsonl opening opening.jsonl \
  --model vase-qwen3:0.6b --no-think --num-predict 96
```

For the pinned Mistral build, omit the three model-specific options. This probe is separate from the [solo qualification and matched study](../../../docs/TEAM_HARNESS.md#solo-qualification-for-network-comparisons).

## Notebook check

In a separate two-player test, the same model copied simulator revision settings into a syntactically valid plan. After removing internal configuration fields from the notebook input and closing with a short planning question, it proposed trying a snap and changing faces after failure. The reflection test used the original recorded plan and the player's own message receipts. The model returned an eligible event ID and repeated the prior plan without explaining when to change course. The checks establish that the inputs and citation validation work. A schema cannot establish that a lesson is useful.
