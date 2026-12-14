"""Public, bounded projection of the authoritative trial log for live observers."""

from collections import deque
import json


class LiveGame:
    def __init__(self, folder, game, public, config, edges, *, games=None):
        self.path = folder / "live.json"
        self.placed = set()
        self.recent = deque(maxlen=60)
        self.sequence = 0
        self.state = dict(run=folder.name, game=game, games=games or config.iterations, agents=config.agents,
                          edges=edges, shards=public["shards"], anchors=public["anchors"],
                          simulated_limit=config.simulated_seconds, real_limit=config.decision_seconds,
                          elapsed=0, stage="planning")
        self.publish()

    def publish(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(dict(self.state, placed=sorted(self.placed), events=list(self.recent))))
        tmp.replace(self.path)

    def record(self, phase, row):
        if phase == "final":
            self.state.update(stage=row["stop"], elapsed=row["elapsed_sim_seconds"])
            if row["correct"] != len(self.placed):
                raise ValueError("live placement count differs from authoritative score")
        elif phase == "completed":
            self.state.update(stage="playing", elapsed=row["end"])
            kind = row["kind"]
            targets = row.get("recipients", [])
            if kind.startswith("request_") or kind in ("offer_transfer", "give"):
                targets = [row["recipient"]] if "recipient" in row else []
            elif kind.startswith("accept_") or kind == "decline":
                targets = [row["requester"]]
            if kind == "snap" and row["result"] is True:
                self.placed.add(int(row["shard"]))
                self.placed.update(map(int, row.get("followers", {})))
            if targets or kind in ("check", "fit", "snap", "join", "accept_compare"):
                self.sequence += 1
                self.recent.append(dict(id=self.sequence, at=row["end"], kind=kind, actor=row["agent"],
                                        to=targets, pair=row.get("pair"), text=row.get("text"),
                                        result=row.get("result") if kind in ("fit","check","join","snap","accept_compare") else None))
        elif phase == "header":
            self.state["stage"] = "playing"
        else:
            return
        self.publish()
