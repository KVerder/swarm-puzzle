# Mandatory packet experiment

**Public development material.** The frozen Mistral qualification at [7861355](../mistral-7b-20261215/README.md) remains a failure and its private cases are retired. This diagnostic used all 512 presentations of development seed 137. The same model, machine, one-slot settings and server build were used. Each presentation requested explicit communication or silence. These numbers measure instruction following only.

## Change one requirement

Starting with the old guide and adapter, prepare each request once. Deep copy it and append `packet` to the root `required` list in the copy. Rehash the request. Shuffle the two variants within each decision using Python Random(5622) in the station schedule order. Use a fresh context for every answer. Offline verification checked the raw replies and settings against each variant and checked equality of rendered prompts, token IDs, seeds and all other schema fields. In a separate run use the new schema and initial guide revision with the standard station runner.

| Mistral 7B v0.3 Q4_K_M | Packet key /512 | Sent when asked /192 | Exact packet /192 | Sent despite silence /320 | Both slots correct /512 | Invalid /512 |
|---|---:|---:|---:|---:|---:|---:|
| Optional | 0 | 0 | 0 | 0 | 154 | 67 |
| Required, unchanged prompt | 512 | 157 | 96 | 1 | 208 | 67 |
| Required, first revised guide | 512 | 77 | 41 | 0 | 174 | 70 |

[Counts, identities and original log digests](packet.json). The first two rows share the old adapter hash because the intervention was performed on the prepared request. The third row is a distinct adapter. These development runs cannot qualify a controller.

The mandatory key removed omission. The schema alone improved sending, but 61 of the 157 requested transmissions still had the wrong type, addressee or card. Even with identical prompts, work changed in 53 of 512 decisions. The guide revision explicitly showing the silence object coincided with less sending. Its effects should be checked across models and seeds.

## Physical reasoning

With the schema change alone Mistral picked the named target on 125 of 128 fine and coarse presentations. It changed its source on **1/64** decisive measurement swaps versus **11/64** irrelevant reversals. None of the 32 fine or coarse cases had four correct answers. It attempted 35 exact failures and 32 pairs ruled out by inspection. The validator blocked all 67 attempts. This is a model decision failure. Making communication explicit does not address it.

For example, in fine case 0, target 81 reads (116, 363). Face 20 reads (100, 310) and face 97 reads (82, 361). Even after rounding and 8% error, the latter area can be at most 82.5/0.92 ≈ 89.7 while the target area must be at least 115.5/1.08 ≈ 106.9. Both intervals overlap for the former face. Mistral chose 97, then chose 97 again after the readings changed places. The numerical evidence supports only one of those decisions. This example uses the public generator in [model_stations.py](../../../swarm/v3/model_stations.py).
