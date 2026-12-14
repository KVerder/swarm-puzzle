"""Regenerate five public and private fixtures, recheck the opportunity audit and replay the decisions."""

import json
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.audit_request_opportunities import main as opportunities
from scripts.check_paired_trials import replay
from scripts.paired_trials import prepare_fractures


def check(root, archive):
    with tarfile.open(archive / "trial-logs.tar.gz") as log:
        log.extractall(root, filter="data")
    prepare_fractures(root / "fresh", root / "private", 119000, count=5, shard_count=45)
    def public_rows(path):
        return [{k:v for k,v in json.loads(line).items() if k != "private_hashes"}
                for line in path.read_text().splitlines()]
    if public_rows(root / "fresh/fractures.jsonl") != public_rows(archive / "fractures.jsonl"):
        raise ValueError("regenerated fracture digests differ")
    logs = sorted((root / "games").glob("trial-*.jsonl"))
    if len(logs) != 5 or json.loads(json.dumps(opportunities(logs))) != json.loads(
        (archive / "opportunity-audit.json").read_text()
    ):
        raise ValueError("historical request opportunities changed")
    for n, log in enumerate(logs, 1):
        public = (root / f"observations-{n:02}.json").read_bytes()
        if public != (root / f"fresh/observations-{n:02}.json").read_bytes():
            raise ValueError("archived observations differ")
        plans = json.loads((log.parent / f"before-{n:02}.json").read_text())
        _, counts, digest = replay(
            log, root / f"private/fracture-{n:02}", json.loads(public), [p["strategy"] for p in plans], None
        )
        print(log.name, counts["decisions"], digest, flush=True)


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        check(Path(tmp), Path("results/v2/ten-agent-ring-45-five"))
