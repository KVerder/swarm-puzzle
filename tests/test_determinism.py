"""Builds and runs must be bit-identical across processes (different PYTHONHASHSEED)."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = """
import hashlib, networkx as nx
from swarm.asset import build_puzzle, load_vase
from swarm.engine import World, EngineConfig
from swarm.baselines import GreedyAgent, run
pz = build_puzzle(load_vase("polyhaven-antique-ceramic-vase-01.glb"), 16, 0.5, seed=9)
h = hashlib.sha256()
for s in pz.shards:
    h.update(s.mesh.vertices.tobytes()); h.update(s.mesh.faces.tobytes()); h.update(s.true_pose.tobytes())
    for f in s.faces: h.update(f.samples.tobytes())
h.update(str(pz.adjacency).encode())
w = World(pz, nx.watts_strogatz_graph(4, 2, 0.3, seed=1), EngineConfig(seed=4, noise_sigma=0.15))
run(w, {a: GreedyAgent(seed=a) for a in range(4)}, 150)
print(h.hexdigest(), w.state_digest())
"""


def test_bit_identical_across_processes():
    outs = []
    for hs in ("1", "2"):
        env = dict(os.environ, PYTHONHASHSEED=hs)
        r = subprocess.run([sys.executable, "-c", SCRIPT], cwd=ROOT, env=env, capture_output=True,
                           text=True, timeout=600)
        assert r.returncode == 0, r.stderr[-2000:]
        outs.append(r.stdout.strip())
    assert outs[0] == outs[1]
