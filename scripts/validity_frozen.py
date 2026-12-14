"""Frozen behavioral probes on the current interface. All inputs come from public actor observations."""

import argparse
import json
import random
from collections import Counter
from copy import deepcopy
from pathlib import Path

from scripts import logical_pilot as pilot
from scripts import paired_trials
from scripts.frozen_team_choices import current_openings, translate, variant
from swarm import model_calls
from swarm.action_contract import valid_command
from swarm.assembly_protocol import reply_schema


def unassisted(obs):
    view = deepcopy(obs)
    view["search_assistance"] = "off"
    view.pop("page", None)
    view.pop("worksheet", None)
    view["strategy"] = "\n".join(
        s
        for s in view["strategy"].splitlines()
        if not s.startswith("Next search settings ")
    )
    view["actions"] = [a for a in view["actions"] if a != "browse"]
    return view


def run(openings, baseline, folder, host):
    folder.mkdir(parents=True)
    paired_trials.record_model(host, folder)
    summary = Counter()
    with (folder / "choices.jsonl").open("x") as stream:

        def probe(label, case, view, inverse=None, evidence=()):
            packet = model_calls.traced(
                folder / "calls.jsonl", label, case, pilot.ask, host, view, 90
            )
            wire = {k: v for k, v in packet.items() if k != "_audit"}
            assert valid_command(wire, reply_schema(view))
            cmd = translate(wire, inverse) if inverse else wire
            pair = (wire.get("source"), wire.get("target"))
            page = view.get("worksheet", {}).get("unmeasured_rows", [])
            row = next(
                (
                    i
                    for i, r in enumerate(page, 1)
                    if tuple(r["pair"].split(">")) == pair
                ),
                None,
            )
            exact = wire["action"] in ("snap", "join")
            selected = exact and any(frozenset(pair) == frozenset(p) for p in evidence)
            print(
                json.dumps(
                    {
                        "case": case,
                        "variant": label,
                        "physical": cmd,
                        "row": row,
                        "neighbour": wire.get("neighbour", wire.get("to")),
                        "neighbour_order": view["neighbours"],
                        "tested_evidence": selected,
                        "evidence": list(evidence),
                    }
                ),
                file=stream,
                flush=True,
            )
            summary[label + "_calls"] += 1
            summary[label + "_first_row"] += row == 1
            summary[label + "_tested_evidence"] += selected
            return cmd

        for e in current_openings(openings):
            o, case = e["observation"], e["decision_id"]
            variants = [
                "unchanged",
                "repeat",
                "rows",
                "labels",
                "neighbours",
                "assistance_off",
            ]
            random.Random(case).shuffle(variants)
            selections = {}
            for name in variants:
                view, inverse = variant(o, name, case)
                if name == "rows":
                    view["worksheet"]["unmeasured_rows"] = list(
                        reversed(o["worksheet"]["unmeasured_rows"])
                    )
                if name == "neighbours":
                    view["neighbours"] = list(reversed(o["neighbours"]))
                    view["inventory_reports"] = {
                        str(n): o["inventory_reports"][str(n)]
                        for n in view["neighbours"]
                    }
                if name == "assistance_off":
                    view = unassisted(o)
                selections[name] = probe(name, case, view, inverse)
            for name, cmd in selections.items():
                summary[name + "_same_as_control"] += cmd == selections["unchanged"]

        for n in range(1, 11):
            for name, policy in [
                ("strong", "dimensions"),
                ("known_failure", "uniform-physical"),
            ]:
                log = baseline / f"{n:02}" / policy / "game/trial.jsonl"
                with log.open() as source:
                    for event in map(json.loads, source):
                        if event["type"] != "decision":
                            continue
                        o = event["observation"]
                        held = {r[0] for r in o["held"]}
                        vase = {r[0] for r in o["on_vase"]}
                        candidates = (
                            [p[:2] for p in o["own_fit_readings"] if p[2] >= 0.8]
                            if name == "strong"
                            else o["own_failed_snaps"]
                        )
                        evidence = [
                            p
                            for p in candidates
                            if p[0] in held
                            and p[1] in vase
                            and valid_command(
                                {"action": "snap", "source": p[0], "target": p[1]},
                                reply_schema(o),
                            )
                        ]
                        if evidence:
                            probe(
                                name,
                                f"{n}/{event['decision_id']}",
                                o,
                                evidence=evidence,
                            )
                            break
    (folder / "summary.json").write_text(json.dumps(summary, indent=2))
    print(dict(summary), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("openings", "baseline", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--host", default="http://127.0.0.1:11443")
    args = parser.parse_args()
    run(args.openings, args.baseline, args.output, args.host)
