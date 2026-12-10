# Statistics: rules_sweep

40 runs; 27 free shards; cap 600 s physical time. Means with 95 % t-intervals over seeds. Rank tests: Kruskal-Wallis across graphs; pairwise Mann-Whitney U (two-sided), Holm-corrected; effect size Cliff's δ (positive = first graph larger). Times to a level are censored at the cap (entered as the cap in rank tests).

## Noise σ = 0.2

| graph | n | correct at end | wrong | solved | median time to 100 % (s) | message tokens | messages / s |
|---|---|---|---|---|---|---|---|
| no communication | 5 | 24.4 ± 1.7 | 0.0 ± 0.0 | 0/5 | >600 | 0.0 ± 0.0 | 0.0 ± 0.0 |
| ring (2) | 5 | 27.0 ± 0.0 | 0.0 ± 0.0 | 5/5 | 177 | 420.0 ± 35.3 | 0.4 ± 0.1 |
| lattice (4) | 5 | 27.0 ± 0.0 | 0.0 ± 0.0 | 5/5 | 163 | 448.8 ± 101.2 | 0.4 ± 0.1 |
| complete | 5 | 27.0 ± 0.0 | 0.0 ± 0.0 | 5/5 | 166 | 431.2 ± 32.7 | 0.4 ± 0.1 |

- **correct at end**: Kruskal-Wallis H = 18.6, p = 0.000338. Significant pairs (Holm p < 0.05): no communication vs ring (2): δ = -1.00, p_adj = 0.0425; no communication vs lattice (4): δ = -1.00, p_adj = 0.0425; no communication vs complete: δ = -1.00, p_adj = 0.0425.
- **time to 50 %**: Kruskal-Wallis H = 4.4, p = 0.221. No pair significant after Holm correction.
- **time to 100 %**: Kruskal-Wallis H = 11.4, p = 0.00985. Significant pairs (Holm p < 0.05): no communication vs ring (2): δ = +1.00, p_adj = 0.045; no communication vs lattice (4): δ = +1.00, p_adj = 0.045; no communication vs complete: δ = +1.00, p_adj = 0.045.
- **message tokens**: Kruskal-Wallis H = 0.5, p = 0.773. No pair significant after Holm correction.
- **communication rate vs success rate** (runs with communication): Spearman ρ = 0.76 [bootstrap 95 % CI 0.43, 0.94], p = 0.00108, n = 15.

## Noise σ = 0.3

| graph | n | correct at end | wrong | solved | median time to 100 % (s) | message tokens | messages / s |
|---|---|---|---|---|---|---|---|
| no communication | 5 | 0.0 ± 0.0 | 0.0 ± 0.0 | 0/5 | >600 | 0.0 ± 0.0 | 0.0 ± 0.0 |
| ring (2) | 5 | 0.0 ± 0.0 | 0.0 ± 0.0 | 0/5 | >600 | 1527.6 ± 89.3 | 0.4 ± 0.0 |
| lattice (4) | 5 | 0.2 ± 0.6 | 0.0 ± 0.0 | 0/5 | >600 | 1785.6 ± 68.6 | 0.5 ± 0.0 |
| complete | 5 | 1.2 ± 2.0 | 0.0 ± 0.0 | 0/5 | >600 | 2019.4 ± 141.8 | 0.6 ± 0.0 |

- **correct at end**: Kruskal-Wallis H = 4.4, p = 0.221. No pair significant after Holm correction.
- **time to 50 %**: identical in all runs; no test.
- **time to 100 %**: identical in all runs; no test.
- **message tokens**: Kruskal-Wallis H = 12.5, p = 0.00191. Significant pairs (Holm p < 0.05): ring (2) vs lattice (4): δ = -1.00, p_adj = 0.0239; ring (2) vs complete: δ = -1.00, p_adj = 0.0238; lattice (4) vs complete: δ = -1.00, p_adj = 0.0239.
- **communication rate vs success rate** (runs with communication): Spearman ρ = 0.39 [bootstrap 95 % CI -0.07, 0.74], p = 0.147, n = 15.

