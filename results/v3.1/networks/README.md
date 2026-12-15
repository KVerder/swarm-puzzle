# Does the graph intervention change routing opportunities?

**Yes, under a multihop traffic model.** On fourteen seats at degree six, random regular graphs and the original ring give mean distances 1.540 and 1.615. Replacing the ring with two modules joined by two edges raises mean distance to 1.835. It also more than doubles the busiest actor's potential send workload relative to random regular graphs. At degree four the ring and modular graphs have similar mean distances, yet the modular graph concentrates much more work on its gateways. This motivates studying a family with a narrow cut alongside random regular graphs.

Each actor has exactly \(k\) possible direct recipients. Uniform relabelling gives any fixed pair of distinct actors direct access with probability \(k/(n-1)\) in **all** families. Only the degree contrast changes this probability. A strategy using one isolated exchange with a predetermined peer has little reason to respond to graph shape. Repeated exchanges, alternative recipients and relays can change this.

## Structural audit

All 3,072 graphs come from 256 public block seeds per size, crossed with two degrees and three families. This diagnostic used no game data. Every graph passed simple undirected connectivity, node and degree checks. Every modular graph had edge connectivity two. All sampled random and ring graphs had edge connectivity equal to their degree. For all 1,024 matched random versus modular pairs, modular mean distance and peak load were larger. The degree-four clustering distributions overlap. No graph was selected for favorable diagnostic values.

| Actors | Degree | Family | Mean hops | Fraction ≥3 hops | Mean clustering | Mean half cut | Mean peak load |
|---:|---:|---|---:|---:|---:|---:|---:|
| 14 | 4 | ring | 2.154 | .385 | .500 | 6 | 2.154 |
| 14 | 4 | random | 1.857 | .164 | .200 | 15.172 | 2.210 |
| 14 | 4 | modular | 2.179 | .385 | .381 | 2 | 3.892 |
| 14 | 6 | ring | 1.615 | .077 | .600 | 12 | 1.615 |
| 14 | 6 | random | 1.540 | .002 | .361 | 22.742 | 1.677 |
| 14 | 6 | modular | 1.835 | .297 | .857 | 2 | 3.769 |
| 28 | 4 | ring | 3.889 | .704 | .500 | 6 | 3.889 |
| 28 | 4 | random | 2.436 | .499 | .089 | 28.523 | 3.112 |
| 28 | 4 | modular | 3.000 | .571 | .163 | 2 | 8.034 |
| 28 | 6 | ring | 2.778 | .556 | .600 | 12 | 2.778 |
| 28 | 6 | random | 1.953 | .175 | .165 | 43.680 | 2.225 |
| 28 | 6 | modular | 2.540 | .462 | .340 | 2 | 7.611 |

Distances are unweighted over all distinct unordered pairs. Clustering averages local coefficients. The half cut counts edges crossing the prescribed first versus second half of a common shuffled seating. This is the planted boundary in modular graphs, a contiguous half of the ring and a random split in random regular graphs. It is distinct from the minimum number of edges needed to disconnect a graph (`edge_cut`). The archive also includes diameter and the second-smallest eigenvalue of the normalized Laplacian (`lambda2`).

Peak load is a stress calculation. Every origin sends one unit split equally over the other actors. Traffic for a pair splits equally among its shortest paths. An actor must send its own unit plus forward traffic, with no charge for receipt. Its load is \(1+2B(v)/(n-1)\) where \(B\) is unnormalized undirected node betweenness excluding endpoints. The factor two counts both directions. The table averages the largest actor load per graph. This assumes perfect routing and divisible traffic. Real teams can generate different volumes, choose local partners, route poorly or refrain from sending entirely. This check establishes a potential bottleneck only.

## Generation and interpretation

* Use one shuffled actor permutation per size and seed. Share it across all treatments to keep the partition and ring order fixed across degrees. Independent SHA-256-addressed random streams draw the other graph features for each degree and family. Rebuild the final adjacency in ascending actor order so iteration order cannot encode the latent permutation.
* The ring connects the nearest \(k/2\) actors in each direction along the shuffled cycle. Ring edges nest across degrees.
* The random arm draws a uniform labelled simple regular graph, rejecting disconnected graphs. No lattice or modular isomorphism exclusion applies. Independent degree-specific draws mean the density contrast compares ensembles. Individual random graphs at degree six can lose edges present at degree four.
* For the modular arm draw two independent connected regular graphs of size \(n/2\) as above, choose one edge uniformly from each, remove them and pair the four endpoints across halves using a fair coin. A connected even-regular graph cannot have a bridge because every cut has even size. Both halves stay connected and all degrees are preserved. The cut stays fixed at two while degree increases. The modular density contrast primarily adds within-module opportunities.
* The target is the effect of these **generators**. At 14 seats and degree six, each module starts as a seven-clique. All draws in this cell are relabellings of one shape. Each ring cell also has one shape. Multiple draws do not constitute independent replications across unlabelled shapes. The comparison varies path lengths, load, clustering and other properties jointly. Changing size from 14 to 28 at fixed degree also changes density and should be treated as a separate design.

### Why the random sampler is uniform

The [NetworkX random regular generator](https://github.com/networkx/networkx/blob/networkx-3.7/networkx/generators/random_graphs.py) gives an asymptotic guarantee under degree restrictions. For these small graphs we count exact labelled completions as proposed in the [V3 design](../../../docs/design-v3/01-study.md).

At each step remove the lowest-index vertex of highest remaining degree and specify all its remaining neighbours. For a choice of \(a_d\) neighbours from each residual-degree class of size \(m_d\) after removing the pivot, there are \(\prod_d {m_d \choose a_d}\) possible labelled subsets. All have the same number of completions by relabelling. Multiply that count by the subset multiplicity to get the branch's integer weight. Recursive counts depend only on the residual-degree histogram. An empty histogram has one completion.

A uniform integer below the root count indexes the branch, the labelled subset within that branch and the remaining completion by successive integer division. Each finished graph has one path because the pivot rule is deterministic. This gives a bijection before connectivity rejection, assuming uniform pseudorandom bounded integers. Rejecting a full disconnected sample conditions on connectivity. Abort after 1,024 failed proposals. Repeated shapes and repeated labelled graphs are allowed.

[Tests](../../../tests/test_v31_networks.py) exhaustively compare the complete rank image against independently enumerated labelled edge subsets on five small degree sequences. They include all 70 six-node degree-two graphs before connectivity rejection. They also compare the [NetworkX betweenness convention](https://github.com/networkx/networkx/blob/networkx-3.7/networkx/algorithms/centrality/betweenness.py) with explicit enumeration of all shortest paths on a modular graph.

## Reproduction

From the repository root with the locked Python environment, run `python -m feasibility.networks` and `python -m pytest -q tests/test_v31_networks.py`. The [generator](../../../feasibility/networks.py) writes [graphs.csv](graphs.csv) for seeds 91000 through 91255 inclusive. Each graph is encoded in graph6 format using node order 0 through \(n-1\). Decode using `networkx.from_graph6_bytes(row["graph6"].encode("ascii"))`. Metrics are rounded to eight decimal places in the archive and the table reports unweighted means. Numerical libraries can differ in the last digits.
