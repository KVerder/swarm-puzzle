"""Fast regression fixtures from real prompts. Run scripts/check_team_archive.py for full replay."""

import copy
import json
import tarfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts.check_paired_trials import verify_choice
from swarm.action_contract import valid_command
from swarm.assembly_protocol import reply_schema
from swarm.team import Rendezvous

ARCHIVE = Path(__file__).resolve().parents[1] / "results/v2/ten-agent-ring-45-five/trial-logs.tar.gz"


def test_request_windows_can_register_consent():
    seen = []
    with tarfile.open(ARCHIVE) as archive:
        for i in (2, 4):
            busy = set()
            path = next(f for f in archive if f.name.endswith(f"games/trial-{i:02}.jsonl"))
            for line in archive.extractfile(path):
                e = json.loads(line)
                if e["type"] == "scheduled":
                    busy.update(e["participants"])
                if e["type"] == "completed":
                    busy.difference_update(e["participants"])
                if e["type"] != "decision" or not e["observation"]["requests"]:
                    continue
                verify_choice(e)
                assert e["reply"]["action"] != "accept_compare"
                o = dict(
                    e["observation"],
                    capability_revision=2,
                    communication="full",
                    search_assistance="optional",
                )
                (q,) = o["requests"]
                assert q["requester"] in busy
                rid = q["request"]
                cmd = dict(action="accept_compare", request=rid)
                if len(q["pair"]) == 1:
                    cmd["target"] = o["on_vase"][0][0]
                assert valid_command(cmd, reply_schema(o))
                table = SimpleNamespace(requests={rid: q})
                queue = Rendezvous(table, [[] for _ in range(10)], lambda *a, **k: None, 15)
                queue.book(e["agent"], cmd, e["decision_id"], e["time"])
                assert queue.waiting == {q["requester"], e["agent"]}
                seen.append(i)
                if len(seen) == 1:
                    altered = copy.deepcopy(e)
                    altered["reply"]["source"] = "fabricated"
                    with pytest.raises(ValueError, match="decoded command"):
                        verify_choice(altered)
    assert seen == [2] * 10 + [4] * 12
