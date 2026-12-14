"""Compare stateless decisions on one recorded position without advancing the game."""

import argparse
from copy import deepcopy
import json
from pathlib import Path
from urllib.request import Request, urlopen

from scripts.logical_pilot import MODEL, decision_request
from swarm.action_contract import valid_command
from swarm.capabilities import team_rules


def variants(observation):
    """Change display order after constructing the schema. Preserve worksheet rank."""
    if observation.get("brief_revision") != 1:
        raise ValueError("select a decision recorded with team brief revision 1")
    current = decision_request(observation)
    previous = team_rules({k: v for k, v in observation.items() if k != "brief_revision"})
    for label, instructions in (("previous", previous), ("current", current["messages"][0]["content"])):
        request = deepcopy(current)
        request["messages"][0]["content"] = instructions
        yield label, request
        if len(observation["held"]) > 1:
            reversed_faces = deepcopy(request)
            user = reversed_faces["messages"][1]
            view = json.loads(user["content"])
            view["held"].reverse()
            user["content"] = json.dumps(view, separators=(",", ":"))
            yield label + "-reverse-held", reversed_faces
    schema = deepcopy(current)
    schema["format"]["anyOf"].reverse()
    yield "current-reverse-schema", schema
    if observation["latest_result"] is not None:
        hidden = deepcopy(current)
        user = hidden["messages"][1]
        view = json.loads(user["content"])
        del view["latest_result"]
        user["content"] = json.dumps(view, separators=(",", ":"))
        yield "current-history-only", hidden
    yield "current-repeat", current


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("log", type=Path)
    cli.add_argument("decision_id")
    cli.add_argument("output", type=Path)
    cli.add_argument("--model", default=MODEL)
    cli.add_argument("--host", default="http://127.0.0.1:11434")
    cli.add_argument("--no-think", action="store_true", help="disable reasoning for a compatible probe model")
    cli.add_argument("--num-predict", type=int, help="optional generation cap for the diagnostic")
    args = cli.parse_args()
    with args.log.open() as stream:
        obs = next((row["observation"] for row in map(json.loads, stream)
                    if row["type"] == "decision" and row["decision_id"] == args.decision_id), None)
    if obs is None:
        cli.error("unknown decision ID")
    schema = decision_request(obs)["format"]
    with args.output.open("x") as stream:
        for label, body in variants(obs):
            body["model"] = args.model
            if args.no_think:
                body["think"] = False
            if args.num_predict is not None:
                body["options"]["num_predict"] = args.num_predict
            req = Request(args.host + "/api/chat", data=json.dumps(body).encode(),
                          headers={"Content-Type": "application/json"})
            with urlopen(req, timeout=180) as reply:
                response = json.load(reply)
            try:
                command = json.loads(response["message"]["content"])
                valid = valid_command(command, schema)
            except (KeyError, ValueError):
                command, valid = None, False
            record = dict(decision_id=args.decision_id, variant=label, valid=valid,
                          request=body, response=response)
            print(json.dumps(record), file=stream, flush=True)
            print(label, "valid" if valid else "invalid", command)


if __name__ == "__main__":
    main()
