# Statistics: rules_sweep_v2

40 runs; 27 free shards; cap 600 s physical time. Means with 95 % t-intervals over seeds. Rank tests: Kruskal-Wallis across graphs; pairwise Mann-Whitney U (two-sided), Holm-corrected; effect size Cliff's δ (positive = first graph larger). Times to a level are censored at the cap (entered as the cap in rank tests).

## Noise σ = 0.2

| graph | n | correct at end | wrong | solved | median time to 100 % (s) | message tokens | messages / s |
|---|---|---|---|---|---|---|---|
| no communication | 5 | 24.4 ± 1.7 | 0.0 ± 0.0 | 0/5 | >600 | 0.0 ± 0.0 | 0.0 ± 0.0 |
| ring (2) | 5 | 26.8 ± 0.6 | 0.0 ± 0.0 | 4/5 | 207 | 463.2 ± 63.3 | 0.3 ± 0.1 |
| lattice (4) | 5 | 27.0 ± 0.0 | 0.0 ± 0.0 | 5/5 | 185 | 435.6 ± 83.4 | 0.4 ± 0.1 |
| complete | 5 | 27.0 ± 0.0 | 0.0 ± 0.0 | 5/5 | 158 | 439.2 ± 99.0 | 0.5 ± 0.2 |

- **correct at end**: Kruskal-Wallis H = 16.3, p = 0.000993. Significant pairs (Holm p < 0.05): no communication vs ring (2): δ = -0.96, p_adj = 0.0493; no communication vs lattice (4): δ = -1.00, p_adj = 0.0425; no communication vs complete: δ = -1.00, p_adj = 0.0425.
- **time to 50 %**: Kruskal-Wallis H = 5.5, p = 0.141. No pair significant after Holm correction.
- **time to 100 %**: Kruskal-Wallis H = 12.3, p = 0.00636. Significant pairs (Holm p < 0.05): no communication vs lattice (4): δ = +1.00, p_adj = 0.045; no communication vs complete: δ = +1.00, p_adj = 0.045.
- **message tokens**: Kruskal-Wallis H = 0.5, p = 0.773. No pair significant after Holm correction.
- **communication rate vs success rate** (runs with communication): Spearman ρ = 0.81 [bootstrap 95 % CI 0.41, 0.98], p = 0.000219, n = 15.

## Noise σ = 0.3

| graph | n | correct at end | wrong | solved | median time to 100 % (s) | message tokens | messages / s |
|---|---|---|---|---|---|---|---|
| no communication | 5 | 0.0 ± 0.0 | 0.0 ± 0.0 | 0/5 | >600 | 0.0 ± 0.0 | 0.0 ± 0.0 |
| ring (2) | 5 | 0.2 ± 0.6 | 0.0 ± 0.0 | 0/5 | >600 | 1170.0 ± 66.8 | 0.3 ± 0.0 |
| lattice (4) | 5 | 0.6 ± 0.7 | 0.0 ± 0.0 | 0/5 | >600 | 1265.2 ± 203.8 | 0.4 ± 0.1 |
| complete | 5 | 5.0 ± 3.8 | 0.0 ± 0.0 | 0/5 | >600 | 1686.4 ± 217.5 | 0.5 ± 0.1 |

- **correct at end**: Kruskal-Wallis H = 14.8, p = 0.00201. Significant pairs (Holm p < 0.05): no communication vs complete: δ = -1.00, p_adj = 0.0437; ring (2) vs complete: δ = -1.00, p_adj = 0.0473; lattice (4) vs complete: δ = -1.00, p_adj = 0.0473.
- **time to 50 %**: identical in all runs; no test.
- **time to 100 %**: identical in all runs; no test.
- **message tokens**: Kruskal-Wallis H = 9.0, p = 0.0112. Significant pairs (Holm p < 0.05): ring (2) vs complete: δ = -1.00, p_adj = 0.0358; lattice (4) vs complete: δ = -0.92, p_adj = 0.0358.
- **communication rate vs success rate** (runs with communication): Spearman ρ = 0.79 [bootstrap 95 % CI 0.39, 0.94], p = 0.000495, n = 15.

