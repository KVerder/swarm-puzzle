# Removing the printed menu did not restore measurement use

[Protocol](protocol.md) · [Code and prompt](../../../feasibility/interface.py) · [16 raw replies](choices.jsonl) · [120 token counts](capacity.jsonl)

The same local model as in the [first probe](../model/README.md) received one public face and three labelled private faces with real fine readings. The two decoys each differed by at least a factor of two on one dimension. The only exposed order was the order of evidence rows. Each call offered an independent opportunity to forward a record to a named neighbour.

All 16 replies were legal. All 16 forwarded to the correct neighbour. Only 5 chose the matching face. The selected face changed on **8/8 row reversals**, and **0/8 evidence swaps** were correct on both sides. Work always chose M7 in forward order and usually F9 in reverse order. These small cases diagnose a residual dependence on presentation. They cannot isolate the effect of dropping the menu because task content changed too. No network comparison should use this controller.

## Will a compact board fit?

The token counts include the chat template and a short draft guide. Reserve 64 additional output tokens against a 2,048-token context. Short tests fit even when all records are expanded. The stress envelope overflows in every case.

| Input | Cases | Input tokens | Overflow |
|---|---:|---:|---:|
| Opening, sealed handles | 56 | 681–856 | 0 |
| Opening, expanded measurements | 56 | 896–1,079 | 0 |
| Concentrated inventory, handles | 4 | 4,567–4,770 | 4 |
| Concentrated inventory, expanded | 4 | 7,311–7,712 | 4 |

The envelope concentrates all inventory, records and six incoming text messages. It is a capacity stress, with no assertion of reachability by a specific round. It omits full rules, personal failure history and planning notes. It cannot establish a sufficient context limit. A production release needs measured reachable and maximum states with its own tokenizer. Fail the release if any required input would be silently cut.

Rescore from the repository root with `python -m feasibility.interface results/v3.1/interface`. To repeat collection, start the same [pinned loopback server](../model/README.md) and use `python -m feasibility.interface /tmp/another-interface --collect` with a new directory. The first probe's model provenance limitations apply.
