"""Hold the saved second inspection fixed and vary the command spelling alone."""
import argparse
from copy import deepcopy
import gzip
import json
from pathlib import Path

from scripts import logical_pilot as pilot
from scripts.probe_observer import interview
from swarm.assembly_protocol import solo_manual


def relabel(value, name):
    """Relabel command tokens in structured history, preserving the original strategy and ids."""
    if isinstance(value, list):
        return [relabel(item, name) for item in value]
    if isinstance(value, dict):
        return {k: relabel(v, name) for k, v in value.items()}
    return name if value == "fit" else value


def run(args):
    exchange = json.loads(args.exchange.read_text())
    price_view = json.loads(exchange["cost_review"]["request"]["messages"][1]["content"])
    prior = json.loads(exchange["decision"]["request"]["messages"][1]["content"])
    assert prior["action_history"]["comparisons"] == 1
    assert prior["own_fit_readings"] == [["0.0", "2.0", 0.0315]]
    with gzip.open(args.out, "xt") as f:
        for name in ("fit", "inspect_edges"):
            wire = deepcopy(exchange["decision"])
            request = wire["request"]
            request["format"] = relabel(request["format"], name)
            request["messages"][0]["content"] = solo_manual(3).replace("inspect_edges", name)
            request["messages"][1]["content"] = json.dumps(relabel(prior, name), separators=(",", ":"))
            cmd = relabel(price_view["selected_command"], name)
            wire["response"]["message"]["content"] = json.dumps(cmd, separators=(",", ":"))
            body = pilot.prediction_request(wire, price_view["cost_quote"], 0)
            prediction = pilot.predict_attachments(args.host, body)
            receipt = dict(kind=name, decision_id="4.0.2", pair=prior["own_fit_readings"][0][:2],
                           duration=price_view["cost_quote"]["fixed"]["seconds"], result=0.0315)
            explanation = interview(args.host, wire, receipt)
            print(json.dumps(dict(name=name, predicted=prediction, actual_attached_after=0,
                                  explanation=explanation)), file=f, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exchange", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--host", required=True)
    run(parser.parse_args())
