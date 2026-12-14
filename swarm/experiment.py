"""Validated workbench controls for a single game or an iterated experiment."""

from dataclasses import dataclass, asdict
import math
import networkx as nx

from swarm.graphs import make_graph


@dataclass(frozen=True)
class Experiment:
    agents: int = 10
    graph: str = "ring"
    density: float = 0.3
    randomness: float = 0.2
    seed: int = 0
    fit_noise: float = 0.1
    fracture: int = 10
    decision_seconds: int = 100
    puzzle_seed: int | None = None
    communication: str = "full"
    search_assistance: str = "optional"
    shard_count: int = 30
    iterations: int = 1
    strategy_memory: bool = False
    simulated_seconds: int | None = None

    @property
    def uses_fixture_selector(self):
        return self.shard_count == 30 and self.iterations == 1 and self.puzzle_seed is None

    def __post_init__(self):
        from .team import protocol
        protocol(assistance=self.search_assistance, communication=self.communication)
        if self.simulated_seconds is not None and (type(self.simulated_seconds) is not int or self.simulated_seconds < 1):
            raise ValueError("simulated_seconds must be a positive integer")
        if type(self.strategy_memory) is not bool:
            raise ValueError("strategy_memory must be true or false")
        if self.puzzle_seed is not None and (type(self.puzzle_seed) is not int or not 0 <= self.puzzle_seed < 2**32):
            raise ValueError("puzzle_seed must be an integer from 0 to 4294967295")

        for name, low, high in (
            ("agents", 1, 100),
            ("shard_count", 4, 1000),
            ("iterations", 1, 100),
            ("fracture", 1, 10),
            ("decision_seconds", 1, 1500),
            ("seed", 0, 2**32 - 1),
        ):
            value = getattr(self, name)
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f"{name} must be an integer from {low} to {high}")
        if self.puzzle_seed is not None and self.puzzle_seed + self.iterations > 2**32:
            raise ValueError("puzzle_seed must leave room for every iteration through seed 4294967295")
        for name in ("density", "randomness", "fit_noise"):
            value = getattr(self, name)
            if (
                type(value) not in (int, float)
                or not math.isfinite(value)
                or not 0 <= value <= 1
            ):
                raise ValueError(f"{name} must be between 0 and 1")
        if self.graph not in (
            "empty",
            "ring",
            "star",
            "complete",
            "random_edges",
            "watts_strogatz",
            "barabasi_albert",
        ):
            raise ValueError("unknown graph family")

    def network(self):
        n = self.agents
        if n == 1:
            return nx.empty_graph(n)
        if self.graph == "random_edges":
            m = math.floor(self.density * (n * (n - 1) // 2) + 0.5)
            return nx.gnm_random_graph(n, m, self.seed)
        if self.graph == "watts_strogatz":
            if n == 2:
                return (
                    nx.complete_graph(2) if self.density >= 0.5 else nx.empty_graph(2)
                )
            k = min(
                2 * ((n - 1) // 2), 2 * math.floor(self.density * (n - 1) / 2 + 0.5)
            )
            if k == 0:
                return nx.empty_graph(n)
            return nx.watts_strogatz_graph(n, k, self.randomness, self.seed)
        if self.graph == "barabasi_albert":
            target = self.density * n * (n - 1) / 2
            m = min(range(1, n // 2 + 1), key=lambda k: abs(k * (n - k) - target))
            return nx.barabasi_albert_graph(n, m, self.seed)
        return make_graph(self.graph, n, seed=self.seed)

    def preview(self):
        graph = self.network()
        return {
            "config": asdict(self),
            "edges": sorted(sorted(edge) for edge in graph.edges),
            "density": nx.density(graph),
            "components": nx.number_connected_components(graph),
            "edge_count": graph.number_of_edges(),
            "clustering": nx.average_clustering(graph),
        }
