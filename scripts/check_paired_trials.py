"""Re-execute paired trials from their saved choices, compare event streams and score states."""
import argparse
from collections import Counter, deque
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import time
from unittest.mock import patch

import numpy as np

from scripts import logical_pilot as pilot
from scripts.audit_logical_trials import audit_trial


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def replay(log, asset, public, notes, previous_header):
    original = rows(log)
    header = original[0]
    meta = header["manifest"]
    if previous_header:
        for k in ("ownership", "anchors", "hands", "poses", "edges"):
            if header[k] != previous_header[k]:
                raise ValueError(f"unmatched initial state: {k}")
    choices = [deque() for _ in notes]
    attempts = Counter()
    nominations = {}
    unique = set()
    unresolved = Counter()
    placed = set(header["anchors"])
    occupied = set()
    motions = []
    digest = hashlib.sha256()
    for row in original:
        if row["type"] == "decision":
            agent = row["agent"]
            observation = row["observation"]
            expected_fields = {"agent", "neighbours", "simulated_seconds", "held", "on_vase",
                                    "own_fit_readings", "own_failed_snaps", "recent_events", "strategy"}
            if meta.get("show_budget"):
                expected_fields.update(["turns_including_this_one", "scoring"])
            if meta.get("full_actions"):
                expected_fields.update(["actions", "neighbour_faces", "bench_groups", "seams", "requests", "note"])
                if "wait" in observation["actions"] or not {"fit","snap","request_compare","accept_compare",
                         "request_give","request_receive","accept_transfer","give","message"} <= set(observation["actions"]):
                    raise ValueError("incomplete action vocabulary")
            if set(observation) != expected_fields:
                raise ValueError("unexpected field in the agent observation")
            if observation["strategy"] != notes[agent]:
                raise ValueError("strategy reset or carryover mismatch")
            for inventory in (observation["held"], observation["on_vase"]):
                ids = [tuple(map(int, face.split("."))) for face, area, perimeter in inventory]
                if ids != sorted(set(ids)):
                    raise ValueError("inventory order depended on something other than the face ID")
            reply = row["reply"]
            nominations[agent] = (reply.get("action"), [reply.get("source"), reply.get("target")])
            attempts["decisions"] += 1
            choices[agent].append(row)
        elif row["type"] == "scheduled" and row["kind"] in ("fit", "snap"):
            if nominations.pop(row["agent"], None) != (row["kind"], row["pair"]):
                raise ValueError("action or operands differ from the agent's own reply")
        elif row["type"] == "completed" and row["kind"] == "wait":
            attempts["waits"] += 1
        elif row["type"] == "rejected":
            attempts["rejected"] += 1
        elif row["type"] == "measurement":
            attempts["fits"] += 1
            unique.add((row["agent"], *sorted(row["pair"])))
            attempts["crossings"] += row["crossed_threshold"]
            if abs(row["noisy"]-row["clean"]) > .1001:
                raise ValueError("measurement exceeded its noise bound")
        elif row["type"] == "completed" and row["kind"] == "snap":
            a,b=row["pair"]
            source,target=(int(f.split(".")[0]) for f in (a,b))
            if source in placed or target not in placed or b in occupied:
                raise ValueError("illegal placement")
            attempts["snaps"] += 1
            if row["result"]:
                members = {source, *map(int,row.get("followers",{}))}
                if members & placed:
                    raise ValueError("bench group contains an already placed shard")
                placed.update(members)
                occupied.update([a,b])
                attempts["wrong_attempts_later_corrected"] += unresolved.pop(source,0)
            else:
                attempts["wrong"] += 1
                unresolved[source] += 1
                motion = row["motion"]
                if motion["end_hand"] != motion["segments"][1]["points"][0]:
                    raise ValueError("failed snap did not return shard to its original position")
                attempts["returned"] += 1
            motions.append((row["agent"],source,row["motion"]["end_hand"]))
    def recorded(host, observation, timeout):
        old = choices[observation["agent"]].popleft()
        if old["observation"] != observation:
            raise ValueError("observations diverged during replay")
        return old["reply"]
    output = io.StringIO()
    with np.load(asset/"puzzle.npz") as z:
        geo = {k:z[k] for k in z.files if k.endswith(("_pose","_V"))}
    with subprocess.Popen([sys.executable,pilot.__file__,"verify",str(asset/"siblings.json")],
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as verifier:
        try:
            with patch.object(pilot,"ask",recorded), ThreadPoolExecutor(len(notes)) as pool:
                pilot.trial(public,geo,verifier,"",meta["iteration"]-1,len(notes),meta["decision_budget"],
                            pool,output,time.monotonic()+60,strategies=notes,manifest=meta)
        finally:
            verifier.stdin.close()
    repeated = list(map(json.loads,output.getvalue().splitlines()))
    for replayed in (original,repeated):
        replayed[-1].pop("wall_seconds")
    if original != repeated or any(choices):
        raise ValueError(f"replay diverged: {log}")
    digest.update(json.dumps([sorted(placed), sorted(occupied), motions],sort_keys=True).encode())
    attempts["distinct_fit_readings"] = len(unique)
    _, unfinished = audit_trial(log)
    if unfinished:
        raise ValueError("scheduled operations still outstanding")
    return header, dict(attempts), digest.hexdigest()


def main(root, private):
    report={}
    headers={}
    for arm in ("strategy","no-memory"):
        notes=[""]*3
        trials=[]
        for index in range(1,11):
            log=root/arm/f"trial-{index:02}.jsonl"
            public_file=root/f"observations-{index:02}.json"
            current = notes
            pre_log = log.parent / f"before-{index:02}.json"
            if pre_log.exists():
                summaries = json.loads(pre_log.read_text())
                if [entry["agent"] for entry in summaries] != list(range(len(notes))):
                    raise ValueError("missing pre-trial strategy summary")
                for a,r in enumerate(summaries):
                    feedback = json.loads(r["request"]["messages"][1]["content"])
                    if feedback["your_prior_summary"] != notes[a] or not r["strategy"].strip():
                        raise ValueError("incorrect pre-trial memory")
                current = [r["strategy"] for r in summaries]
                post = json.loads((log.parent/f"strategy-{index:02}.json").read_text())
                for a,r in enumerate(post):
                    feedback = json.loads(r["request"]["messages"][1]["content"])
                    if feedback["your_prior_summary"] != current[a] or not r["strategy"].strip():
                        raise ValueError("incorrect post-trial summary")
            h,counts,digest=replay(log,private/f"fracture-{index:02}",json.loads(public_file.read_text()),
                                   current,headers.get(index))
            if hashlib.sha256(public_file.read_bytes()).hexdigest() != h["manifest"]["digest"]:
                raise ValueError("asset mismatch")
            headers[index]=h
            if arm=="strategy":
                notes=[r["strategy"] for r in json.loads((log.parent/f"strategy-{index:02}.json").read_text())]
            trials.append({"iteration":index,"counts":counts,"terminal_digest":digest})
        report[arm]=trials
        total=Counter()
        for r in trials: total.update(r["counts"])
        print(arm,total,flush=True)
    (root/"paired-replay.json").write_text(json.dumps(report,indent=1))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path); parser.add_argument("private",type=Path)
    opts=parser.parse_args()
    main(opts.root,opts.private)
