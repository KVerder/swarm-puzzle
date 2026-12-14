from collections import defaultdict

import numpy as np
import pytest

from swarm.full_actions import ACTIONS, SCHEMA, TableActions, pose_matrix


@pytest.fixture
def table():
    owner = {1: 0, 2: 0, 3: 1, 4: 2}
    geo, faces, poses = {}, {}, {}
    for shard in range(5):
        pose = np.eye(4)
        pose[:3, 3] = [shard * 0.02, 0.03, 0]
        geo[f"s{shard}_pose"] = pose
        geo[f"s{shard}_V"] = np.array([[0.0, 0.0, 0.0]])
        for j in range(2):
            faces[f"{shard}.{j}"] = {"normal": [0, 1, 0], "centroid_m": [0, 0, 0]}
        if shard:
            poses[shard] = [0.12 * shard, 0, 0.04, 0, 0, 0, 1]
    return TableActions(
        owner,
        {0},
        geo,
        faces,
        poses,
        {0: [0.5, 0, 0.15], 1: [0, 0.5, 0.15], 2: [-0.5, 0, 0.15]},
        {0: [1], 1: [0, 2], 2: [1]},
    )


def exercise(table, actor, action, truth=True, locks=()):
    held = [
        f
        for f in table.faces
        if table.owner.get(int(f.split(".")[0])) == actor and int(f.split(".")[0]) not in table.placed
    ]
    exposed = [f for f in table.faces if int(f.split(".")[0]) in table.placed]
    requests = []

    def verifier(kind, pair, agent):
        requests.append((kind, pair, agent))
        return truth

    e, result = table.plan(
        actor, action, held, exposed, set(locks), set(), [], verifier, bool(action.get("message"))
    )
    evidence, inbox = defaultdict(dict), defaultdict(list)
    result = table.complete(
        e, result, evidence, inbox, defaultdict(list), set(), lambda viewer, a, b: 0.71 + 0.01 * viewer
    )
    return e, result, inbox, requests


def test_both_transfer_directions_need_consent_and_graph_edge(table):
    assert "wait" not in SCHEMA["properties"]["action"]["enum"] == list(ACTIONS)
    with pytest.raises(ValueError, match="neighbour"):
        exercise(table, 0, {"action": "give", "source": "1", "neighbour": 2})
    q, _, _, _ = exercise(table, 0, {"action": "request_give", "source": "1", "neighbour": 1})
    assert table.owner[1] == 0
    with pytest.raises(ValueError, match="incoming"):
        exercise(table, 2, {"action": "accept_transfer", "request": q["request"]})
    _, _, inbox, _ = exercise(table, 1, {"action": "accept_transfer", "request": q["request"]})
    assert table.owner[1] == 1 and inbox[1][0]["received_shard"] == 1
    q, *_ = exercise(table, 0, {"action": "request_receive", "source": "1", "neighbour": 1})
    exercise(table, 1, {"action": "decline", "request": q["request"]})
    assert table.owner[1] == 1
    q, *_ = exercise(table, 0, {"action": "request_receive", "source": "1", "neighbour": 1})
    e, *_ = exercise(table, 1, {"action": "accept_transfer", "request": q["request"]})
    assert table.owner[1] == 0 and e["motion"]["duration"] > 0.2
    exercise(table, 0, {"action": "give", "source": "2", "neighbour": 1})
    assert table.owner[2] == 1


def test_other_agent_can_compare_and_pass_on_their_reading(table):
    q, *_ = exercise(
        table, 0, {"action": "request_compare", "source": "1.0", "target": "3.1", "neighbour": 1}
    )
    _, result, inbox, queries = exercise(table, 1, {"action": "accept_compare", "request": q["request"]})
    assert result == 0.72 and inbox[0][0]["reading"] == result and not queries
    assert not table.requests
    for face in ("2.0", "0.0"):
        e, result, _, queries = exercise(table, 0, {"action": "fit", "source": "1.1", "target": face})
        assert 0.2 == e["duration"] and result == 0.71 and not queries
    with pytest.raises(ValueError):
        exercise(table, 0, {"action": "wait"})


def test_verified_bench_group_moves_rigidly_and_can_be_split_or_placed(table):
    join = {"action": "join", "source": "1.0", "target": "2.1"}
    _, wrong, *_ = exercise(table, 0, join, truth=False)
    assert not wrong and table.group(1) == [1]
    e, _, _, requests = exercise(table, 0, join)
    assert requests == [("snap", ["1.0", "2.1"], 0)] and table.group(1) == [1, 2]
    assert e["duration"] > 0.2
    exercise(table, 0, {"action": "check", "source": "1.0", "target": "2.1"})
    exercise(table, 0, {"action": "split", "source": "2"})
    assert table.group(1) == [1]
    exercise(table, 0, join)
    rel = np.linalg.inv(pose_matrix(table.poses[1])) @ pose_matrix(table.poses[2])
    e, result, _, requests = exercise(table, 0, {"action": "snap", "source": "1.1", "target": "0.0"})
    assert result and requests == [("snap", ["1.1", "0.0"], 0)]
    assert table.placed == {0, 1, 2} and set(e["followers"]) == {"2"}
    assert np.allclose(np.linalg.inv(pose_matrix(table.poses[1])) @ pose_matrix(table.poses[2]), rel)


@pytest.fixture
def assembly(table):
    from swarm.assembly_protocol import AssemblyTable

    current = AssemblyTable(
        table.owner, table.placed, table.geometry, table.faces, table.poses, table.hands, table.neighbours
    )
    current.inventory = {a: {f: [f, 1.2, 3.4] for f in table.faces} for a in table.neighbours}
    return current


def test_visual_fit_has_reach_tilt_and_return_and_costs_less_than_snap(assembly):
    from copy import deepcopy
    from scripts.render_logical_trial import snapshots

    t = assembly
    for match in (True, False):
        simulated = deepcopy(t)
        initial = deepcopy(simulated.poses[1])
        snap, *_ = exercise(deepcopy(t), 0, {"action": "snap", "source": "1.0", "target": "0.0"}, truth=match)
        fit, reading, _, queries = exercise(simulated, 0, {"action": "fit", "source": "1.0", "target": "0.0"})
        assert reading == 0.71 and not queries
        assert fit["motion"]["carry_m"] > 0 and fit["motion"]["rotation_rad"] > 0
        assert simulated.poses[1] == initial and 0 < fit["duration"] < snap["duration"]
        assert set(fit["locks"]) == {1, "0.0"}
        header = {"trial": 1, "poses": t.poses, "hands": t.hands}
        event = {**fit, "type": "completed", "start": 0, "end": fit["duration"], "result": reading}
        final = {"total": 4, "elapsed_sim_seconds": fit["duration"], "wall_seconds": 1}
        frames = snapshots(header, [event], final, 60, 1, 1)
        assert any(frame["poses"][0, 2] > initial[2] + 0.01 for frame in frames)
        assert np.allclose(frames[-1]["poses"][0], initial)


def test_open_comparison_requires_consent_helper_selects_target_and_both_are_busy(assembly):
    t = assembly
    q, _, _, queries = exercise(t, 0, {"action": "request_compare", "source": "1.0", "neighbour": 1})
    assert q["pair"] == ["1.0"] and not queries
    seen = t.observed(1, set(), set(), [])["requests"][0]
    assert seen["shown_edge"] == ["1.0", 1.2, 3.4] and seen["accept_action"] == "accept_compare"
    assert not t.observed(2, set(), set(), [])["requests"]
    with pytest.raises(ValueError):
        exercise(t, 0, {"action": "request_compare", "source": "1.0", "neighbour": 1})
    with pytest.raises(ValueError):
        exercise(t, 2, {"action": "accept_compare", "request": q["request"], "target": "4.1"})
    with pytest.raises(ValueError):
        exercise(t, 1, {"action": "accept_compare", "request": q["request"], "target": "4.1"})
    e, value, inbox, queries = exercise(
        t, 1, {"action": "accept_compare", "request": q["request"], "target": "3.1"}
    )
    assert not queries and e["pair"] == ["1.0", "3.1"] and e["participants"] == [0, 1]
    assert set(e["locks"]) == {1, 3} and inbox[0][0]["reading"] == value and not t.requests


def test_exclusive_collaboration_is_voluntary_local_and_expires(assembly):
    t = assembly
    q, *_ = exercise(t, 0, {"action": "request_collaboration", "neighbour": 1, "seconds": 3})
    assert t.partner(0) is None
    e, value = t.plan(
        1, {"action": "accept_collaboration", "request": q["request"]}, [], [], set(), set(), [], None, False
    )
    e["end"] = 1
    t.complete(e, value, {}, defaultdict(list), {}, set(), None)
    t.now = 1
    assert t.audience(1) == [0]
    with pytest.raises(ValueError, match="exclusive"):
        exercise(t, 1, {"action": "give", "source": "3", "neighbour": 2})
    with pytest.raises(ValueError, match="exclusive"):
        exercise(t, 1, {"action": "snap", "source": "3.1", "target": "0.0"})
    t.now = 4
    assert t.partner(1) is None and t.audience(1) == [0, 2]


def test_schema_addresses_existing_requests_and_keeps_faces_unranked(assembly):
    from swarm.assembly_protocol import reply_schema

    t = assembly
    q, *_ = exercise(t, 0, {"action": "request_compare", "source": "1.1", "neighbour": 1})
    obs = t.observed(1, set(), set(), [])
    obs.update(held=[["3.0", 1, 2], ["3.1", 1, 2]], on_vase=[["0.0", 1, 2], ["0.1", 1, 2]], neighbours=[0, 2])
    variants = {s["properties"]["action"]["const"]: s for s in reply_schema(obs)["anyOf"]}
    assert variants["snap"]["properties"]["source"]["enum"] == ["3.0", "3.1"]
    assert variants["snap"]["properties"]["target"]["enum"] == ["0.0", "0.1"]
    accept = variants["accept_compare"]
    assert accept["properties"]["request"]["enum"] == [q["request"]] and "target" in accept["required"]
    assert set(variants["message"]["properties"]["to"]["enum"]) == {"0", "2", "all"}


def test_duplicate_reminder_is_delivered_once_and_cannot_reopen_a_resolved_request(assembly):
    t = assembly
    t.request_ledger = True
    ask = {"action": "request_compare", "source": "1.1", "neighbour": 1}
    q, *_ = exercise(t, 0, ask)
    assert t.observed(0, set(), set(), [])["outgoing_requests"][0]["request"] == q["request"]
    reminder, _, inboxes, _ = exercise(t, 0, ask)
    assert reminder["reminder"] and inboxes[1][0]["request"] == q["request"] and len(t.requests) == 1
    late, _ = t.plan(0, ask, ["1.1"], [], set(), set(), [], None, False)
    exercise(t, 1, {"action": "decline", "request": q["request"]})
    inboxes = defaultdict(list)
    t.complete(late, True, {}, inboxes, {}, set(), None)
    assert not t.requests and not inboxes[1] and inboxes[0][-1]["status"] == "already resolved"


def test_open_request_schema_excludes_shown_piece_and_unrelated_neighbours(assembly):
    from swarm.assembly_protocol import reply_schema

    t = assembly
    t.request_ledger = True
    q, *_ = exercise(t, 0, {"action": "request_compare", "source": "1.1", "neighbour": 1})
    obs = t.observed(1, set(), set(), [])
    obs.update(held=[["3.0", 1, 2], ["3.1", 1, 2]], on_vase=[["0.0", 1, 2]], neighbours=[0, 2])
    accept = next(
        s for s in reply_schema(obs)["anyOf"] if s["properties"]["action"]["const"] == "accept_compare"
    )
    assert accept["properties"]["request"]["enum"] == [q["request"]]
    assert set(accept["properties"]["target"]["enum"]) == {"0.0", "2.0", "2.1", "3.0", "3.1"}


def test_helper_can_select_exposed_vase_face_and_return_reading(assembly):
    q, *_ = exercise(assembly, 0, {"action": "request_compare", "source": "1.1", "neighbour": 1})
    event, reading, inbox, verifier_requests = exercise(
        assembly, 1, {"action": "accept_compare", "request": q["request"], "target": "0.0"})
    assert event["pair"] == ["1.1", "0.0"]
    assert set(event["locks"]) == {1, "0.0"}
    assert event["mover"] == 0 and event["participants"] == [0, 1]
    assert inbox[0][0] == {"comparison_by": 1, "pair": event["pair"], "reading": reading}
    assert verifier_requests == []


def test_private_bench_schema_exposes_only_previously_delivered_references(assembly):
    from swarm.assembly_protocol import reply_schema, rules_for
    from swarm.disclosures import inventory_reports
    table = assembly
    table.private_benches = table.request_ledger = True
    obs = table.observed(1, set(), set(), [])
    def schema(inbox):
        assert "neighbour_faces" not in obs
        obs.update(held=[["3.0",1,2]], on_vase=[["0.0",1,2]], neighbours=[0,2],
                   group_size=3, recent_events=inbox, inventory_reports=inventory_reports(inbox,[0,2]))
        return {option["properties"]["action"]["const"]: option["properties"]
                for option in reply_schema(obs)["anyOf"]}
    opening = schema([])
    assert "request_receive" not in opening
    assert set(opening["request_compare"]["target"]["enum"]) == {"0.0","3.0"}
    assert "private" in rules_for(obs)
    q, *_ = exercise(table,0,{"action":"request_compare","source":"1.1","neighbour":1})
    obs["requests"] = table.observed(1,set(),set(),[])["requests"]
    disclosed = schema([{"from":2,"text":"Can you ask about shard 8 or face 9.3?"},
                        {"requester":0,"pair":q["pair"]}])
    assert set(disclosed["request_receive"]["source"]["enum"]) == {"1","8","9"}
    assert set(disclosed["accept_compare"]["target"]["enum"]) == {"3.0","0.0"}
    assert obs["inventory_reports"]["2"]["faces"] == ["9.3"]
    assert "2.0" not in disclosed["request_compare"]["target"]["enum"]


def test_remote_requests_cannot_probe_an_undisclosed_id():
    from swarm.disclosures import validate_references
    obs = {"held": [], "on_vase": [], "inventory_reports": {"3": {"faces": ["9.2"], "shards": ["9"]}}}
    for action in ("request_compare", "accept_compare"):
        with pytest.raises(ValueError, match="communicated"):
            validate_references({"action": action, "target": "8.0"}, obs)
        validate_references({"action": action, "target": "9.2"}, obs)
    with pytest.raises(ValueError, match="mentioned"):
        validate_references({"action": "request_receive", "source": "8"}, obs)


def test_solo_model_packet_has_only_physical_actions(assembly):
    from swarm.assembly_protocol import SOLO_ACTIONS, SOLO_GOAL, reply_schema, rules_for
    obs = assembly.observed(0, set(), set(), [])
    obs.update(solo_diagnostic=True, held=[["1.0", 1, 2], ["2.0", 1, 2]],
               on_vase=[["0.0", 1, 2]], inventory_reports={}, group_size=1,
               neighbours=[], recent_events=[], outgoing_requests=[], seams=[["0.1","0.2"]])
    verbs = set()
    for variant in reply_schema(obs)["anyOf"]:
        props = variant["properties"]
        verbs.add(props["action"]["const"])
        assert not {"to", "neighbour", "message", "request"} & set(props)
    assert verbs == set(SOLO_ACTIONS)
    assert rules_for(obs).startswith(SOLO_GOAL)


def test_solo_quote_and_actual_charge_agree_for_all_verbs_without_mutating_table(assembly):
    from copy import deepcopy

    t = assembly
    t.public_cost_quotes = True
    vertices = np.array([[.01, 0, .01], [-.02, 0, .01], [.01, 0, -.03]])
    for face in t.faces:
        shard, index = face.split(".")
        t.geometry[f"s{shard}_f{index}_seg0"] = vertices
        t.geometry[f"s{shard}_f{index}_seg1"] = np.roll(vertices, 1, axis=0)
    # The quote is computable without the solved pose of either loose piece.
    for shard in t.owner:
        del t.geometry[f"s{shard}_pose"]
    held = [f for f in t.faces if f.split(".")[0] in {"1","2"}]
    open_faces = [f for f in t.faces if f.startswith("0.")]
    def quote(table, command):
        before = deepcopy(table.poses)
        quoted = table.quote_solo(0, command, held, open_faces, set(), set(), [])
        assert before == table.poses and not table.reserved_spots
        return quoted
    for verb, target in [("fit","0.0"), ("snap","0.0"), ("join","2.1")]:
        command = {"action": verb, "source":"1.0", "target":target}
        prices = quote(t, command)
        for truth in (True, False):
            event, *_ = exercise(deepcopy(t), 0, command, truth=truth)
            key = "fixed" if verb == "fit" else ("if_correct" if truth else "if_wrong")
            assert event["duration"] == prices[key]["seconds"]
    exercise(t, 0, {"action":"join", "source":"1.0", "target":"2.1"})
    for command in ({"action":"check", "source":"1.0", "target":"2.1"},
                    {"action":"split", "source":"1"}):
        price = quote(t, command)["fixed"]["seconds"]
        event, *_ = exercise(deepcopy(t), 0, command)
        assert price == event["duration"]


def test_structured_comparison_request_and_reply_are_linked_to_one_measurement(assembly):
    from swarm.action_contract import valid_command
    from swarm.assembly_protocol import reply_schema
    from swarm.disclosures import inventory_reports

    table = assembly
    table.structured_receipts = table.private_benches = table.request_ledger = True

    def grammar(actor, held, inbox):
        neighbours = table.neighbours[actor]
        view = table.observed(actor, set(), set(), [])
        view.update(held=[[held, 1, 2]], on_vase=[["0.0", 2, 3]], recent_events=inbox,
                    group_size=3, neighbours=neighbours, action_contract_revision=1,
                    inventory_reports=inventory_reports(inbox, neighbours))
        return reply_schema(view)

    ask = {"action":"request_compare", "source":"1.0", "neighbour":1}
    schema = grammar(0, "1.0", [])
    assert valid_command(ask, schema)
    assert not valid_command({**ask, "neighbour":2}, schema)
    assert not valid_command({**ask, "message":"please compare"}, schema)
    assert not valid_command({**ask, "target":"4.0"}, schema)
    assert valid_command({"action":"message","to":1,"message":"Which piece do you have?"}, schema)
    assert not valid_command({"action":"message","to":2,"message":"hi"}, schema)
    assert not valid_command({"action":"snap","source":"1.0","target":"0.0","note":"hi"}, schema)

    proposal, _, notices, consulted = exercise(table, 0, ask)
    assert not consulted and proposal["receipt"]["status"] == "request_delivered"
    assert notices[1][0]["status"] == "pending"
    rid = proposal["request"]
    answer = {"action":"accept_compare", "request":rid, "target":"3.0"}
    recipient_schema = grammar(1, "3.0", notices[1])
    assert valid_command(answer, recipient_schema)
    assert not valid_command({**answer, "request":rid+1}, recipient_schema)
    completed, result, deliveries, consulted = exercise(table, 1, answer)
    assert not consulted
    assert completed["receipt"] == deliveries[1][-1]
    assert completed["receipt"]["similarity_0_to_1"] == result
    assert completed["receipt"]["pieces_added_to_vase"] == 0
    assert deliveries[0][-1] == {"type":"comparison_result", "from":1, "to":0, "pair":["1.0","3.0"], "request":rid,
                                 "status":"comparison_received", "similarity_0_to_1":result}
    assert not inventory_reports(deliveries[1], [0])["0"]["faces"]


def test_structured_snap_receipt_reports_actual_attachment_delta(assembly):
    from copy import deepcopy
    for correct in (False, True):
        table = deepcopy(assembly)
        table.structured_receipts = True
        event, _, inbox, _ = exercise(table, 0, {"action":"snap","source":"1.0","target":"0.0"}, truth=correct)
        receipt = event["receipt"]
        assert receipt == inbox[0][-1]
        assert receipt["exact_match"] is correct
        assert receipt["pieces_added_to_vase"] == len(table.placed) - 1 == int(correct)
        assert receipt["piece_disposition"] == ("attached_to_vase" if correct else "returned")
        assert "similarity_0_to_1" not in receipt and "result" not in receipt


def test_combined_decision_quotes_every_legal_pair_before_consent(assembly):
    from swarm.assembly_protocol import reply_schema
    from swarm.solo_turn import decode_reply, priced_schema, price_sheet

    t = assembly
    t.public_cost_quotes = True
    vertices = np.array([[.01, 0, .01], [-.02, 0, .01], [.01, 0, -.03]])
    for f in t.faces:
        prefix = "s{}_f{}_".format(*f.split("."))
        t.geometry[prefix + "seg0"] = vertices
        t.geometry[prefix + "seg1"] = np.roll(vertices, 1, axis=0)
    for s in t.owner:
        del t.geometry[f"s{s}_pose"]
    held = ["1.0", "1.1", "2.0", "2.1"]
    vase = ["0.0", "0.1"]
    sheet = price_sheet(t, 0, held, vase, set(), set(), [])
    obs = dict(held=[[f] for f in held], on_vase=[[f] for f in vase], inventory_reports={},
               neighbours=[], requests=[], seams=[], recent_events=[], own_fit_readings=[],
               solo_diagnostic=True, action_contract_revision=1, inspection_action="inspect_edges",
               inspection_intent=1, combined_solo_turn=1, loose_count=2, price_sheet=sheet)
    seen = set()
    for branch in priced_schema(obs, reply_schema(obs))["anyOf"]:
        props = branch["properties"]
        a, op = props["source"]["const"], props["action"]["const"]
        for token in props["target"]["enum"]:
            wire = dict(action=op, source=a, target=token, execute=False, attached_after=0)
            b = decode_reply(wire)["target"]
            quote = t.quote_solo(0, dict(action="fit" if op == "inspect_edges" else op, source=a, target=b),
                                 held, vase, set(), set(), [])
            assert list(map(float, token.split("|")[1:])) == [v["seconds"] for v in quote.values()]
            seen.add((op, a, b))
    expected = {(op,a,b) for a in held for b in held+vase if a[0] != b[0]
                for op in ("inspect_edges", "snap" if b in vase else "join")}
    assert seen == expected
    with pytest.raises(ValueError, match="before its price"):
        decode_reply(dict(action="snap", execute=True, source="1.0", target="0.0|1|2", attached_after=1))


def test_crossed_requests_allow_independent_choices_on_either_route(assembly):
    from swarm.action_contract import valid_command
    from swarm.assembly_protocol import reply_schema
    from swarm.search_workspace import decode_routed, routed_schema

    t = assembly
    t.request_ledger = True
    t.request_interface = 8
    with pytest.raises(ValueError, match="duration"):
        exercise(t, 0, dict(action="request_collaboration", neighbour=1, seconds=6e15))
    outgoing, *_ = exercise(t, 0, dict(action="request_collaboration", neighbour=1, seconds=30))
    incoming, *_ = exercise(t, 1, dict(action="request_collaboration", neighbour=0, seconds="until_ended"))
    obs = t.observed(0, set(), set(), [])
    obs.update(held=[["1.0", 1, 2]], on_vase=[["0.0", 1, 2]], neighbours=[1], verified_memory=8, action_contract_revision=1,
               worksheet=dict(test_at_or_above=.8, measured_rows=[], unmeasured_rows=[dict(pair="1.0>0.0")]),
               inspection_action="inspect_edges")
    assert obs["requests"][0]["request"] == incoming["request"]
    assert obs["outgoing_requests"][0]["request"] == outgoing["request"]
    schema = routed_schema(obs, reply_schema(obs))
    accept = dict(action="accept_collaboration", request=incoming["request"])
    for route in ("direct", "worksheet"):
        for command in (accept, dict(action="decline", request=incoming["request"]),
                        dict(action="request_collaboration", neighbour=1, seconds=30)):
            wire = dict(route=route, **command)
            assert valid_command(wire, schema) and decode_routed(wire, obs) == command
        operands = dict(pair="1.0>0.0") if route == "worksheet" else dict(source="1.0", target="0.0")
        assert valid_command(dict(route=route, action="inspect_edges", **operands), schema)
    exercise(t, 0, accept)
    t.now = 6e15
    assert t.partner(1)["until"] is None
    exercise(t, 1, dict(action="end_collaboration"))
    assert t.partner(0) is None
