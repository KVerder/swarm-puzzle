# Statistics: physical_sweep

120 runs; 27 free shards; cap 600 s physical time. Means with 95 % t-intervals over seeds. Rank tests: Kruskal-Wallis across graphs; pairwise Mann-Whitney U (two-sided), Holm-corrected; effect size Cliff's δ (positive = first graph larger). Times to a level are censored at the cap (entered as the cap in rank tests).

## Noise σ = 0.2

| graph | n | correct at end | wrong | solved | median time to 100 % (s) | message tokens | messages / s |
|---|---|---|---|---|---|---|---|
| no communication | 10 | 24.9 ± 1.0 | 0.0 ± 0.0 | 0/10 | >600 | 0.0 ± 0.0 | 0.0 ± 0.0 |
| ring (2) | 10 | 27.0 ± 0.0 | 0.0 ± 0.0 | 10/10 | 139 | 415.8 ± 44.0 | 0.5 ± 0.1 |
| small world (2) | 10 | 26.9 ± 0.2 | 0.0 ± 0.0 | 9/10 | 136 | 394.8 ± 42.5 | 0.5 ± 0.1 |
| lattice (4) | 10 | 27.0 ± 0.0 | 0.0 ± 0.0 | 10/10 | 130 | 401.4 ± 34.8 | 0.5 ± 0.0 |
| star | 10 | 26.3 ± 0.9 | 0.0 ± 0.0 | 6/10 | 174 | 394.2 ± 48.9 | 0.4 ± 0.1 |
| complete (9) | 10 | 27.0 ± 0.0 | 0.0 ± 0.0 | 10/10 | 122 | 408.6 ± 48.2 | 0.6 ± 0.0 |

- **correct at end**: Kruskal-Wallis H = 42.5, p = 4.65e-08. Significant pairs (Holm p < 0.05): no communication vs ring (2): δ = -1.00, p_adj = 0.000796; no communication vs small world (2): δ = -0.95, p_adj = 0.00182; no communication vs lattice (4): δ = -1.00, p_adj = 0.000796; no communication vs complete (9): δ = -1.00, p_adj = 0.000796.
- **time to 50 %**: Kruskal-Wallis H = 11.5, p = 0.0427. No pair significant after Holm correction.
- **time to 100 %**: Kruskal-Wallis H = 32.9, p = 3.97e-06. Significant pairs (Holm p < 0.05): no communication vs ring (2): δ = +1.00, p_adj = 0.000944; no communication vs small world (2): δ = +0.90, p_adj = 0.00277; no communication vs lattice (4): δ = +1.00, p_adj = 0.000944; no communication vs complete (9): δ = +1.00, p_adj = 0.000944; star vs complete (9): δ = +0.76, p_adj = 0.0486.
- **message tokens**: Kruskal-Wallis H = 1.2, p = 0.883. No pair significant after Holm correction.
- **communication rate vs success rate** (runs with communication): Spearman ρ = 0.48 [bootstrap 95 % CI 0.18, 0.69], p = 0.000487, n = 50.

## Noise σ = 0.3

| graph | n | correct at end | wrong | solved | median time to 100 % (s) | message tokens | messages / s |
|---|---|---|---|---|---|---|---|
| no communication | 10 | 0.0 ± 0.0 | 0.0 ± 0.0 | 0/10 | >600 | 0.0 ± 0.0 | 0.0 ± 0.0 |
| ring (2) | 10 | 0.1 ± 0.2 | 0.0 ± 0.0 | 0/10 | >600 | 902.4 ± 56.5 | 0.3 ± 0.0 |
| small world (2) | 10 | 0.1 ± 0.2 | 0.0 ± 0.0 | 0/10 | >600 | 921.6 ± 46.2 | 0.3 ± 0.0 |
| lattice (4) | 10 | 0.6 ± 0.5 | 0.0 ± 0.0 | 0/10 | >600 | 1034.4 ± 79.9 | 0.3 ± 0.0 |
| star | 10 | 0.3 ± 0.3 | 0.0 ± 0.0 | 0/10 | >600 | 882.6 ± 77.1 | 0.2 ± 0.0 |
| complete (9) | 10 | 4.1 ± 2.8 | 0.0 ± 0.0 | 0/10 | >600 | 1428.6 ± 240.3 | 0.4 ± 0.1 |

- **correct at end**: Kruskal-Wallis H = 26.3, p = 7.68e-05. Significant pairs (Holm p < 0.05): no communication vs complete (9): δ = -0.80, p_adj = 0.0113; ring (2) vs complete (9): δ = -0.77, p_adj = 0.0232; small world (2) vs complete (9): δ = -0.77, p_adj = 0.0232.
- **time to 50 %**: identical in all runs; no test.
- **time to 100 %**: identical in all runs; no test.
- **message tokens**: Kruskal-Wallis H = 29.0, p = 7.72e-06. Significant pairs (Holm p < 0.05): ring (2) vs complete (9): δ = -1.00, p_adj = 0.00181; small world (2) vs complete (9): δ = -1.00, p_adj = 0.00181; lattice (4) vs complete (9): δ = -0.85, p_adj = 0.0104; star vs complete (9): δ = -1.00, p_adj = 0.00181.
- **communication rate vs success rate** (runs with communication): Spearman ρ = 0.70 [bootstrap 95 % CI 0.50, 0.84], p = 1.49e-08, n = 50.

