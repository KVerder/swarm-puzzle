from pathlib import Path

import networkx as nx
import pytest

from swarm.asset import build_puzzle, load_vase

ROOT = Path(__file__).resolve().parents[1]
GLB = ROOT / "polyhaven-antique-ceramic-vase-01.glb"


@pytest.fixture(scope="session")
def vase():
    return load_vase(GLB)


@pytest.fixture(scope="session")
def pz16(vase):
    return build_puzzle(vase, 16, 0.0, seed=3)


@pytest.fixture(scope="session")
def pz30(vase):
    return build_puzzle(vase, 30, 0.0, seed=1)


@pytest.fixture
def ring4():
    return nx.cycle_graph(4)


@pytest.fixture
def path3():
    return nx.path_graph(3)
