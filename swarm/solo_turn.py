"""Public prices and a single pre-execution decision for a solo player."""
import json


def price_sheet(table, agent, held, exposed, reserved, busy, contacts):
    # A solo bench can change only between turns. Keep the current sheet while the
    # hand, piece poses, groups, available faces and possible destinations coincide.
    seams = table.observed(agent, reserved, set(), contacts)["seams"]
    key = json.dumps([held, exposed, table.poses, table.hands[agent], seams, table.seams(),
                      table.reserved_spots], sort_keys=True)
    if key == getattr(table, "_solo_price_key", None):
        return table._solo_prices

    def prices(op, source, target=None):
        try:
            quote = table.quote_solo(agent, {"action": op, "source": source, "target": target},
                                     held, exposed, reserved, busy, contacts)
        except ValueError:
            return None
        return [v["seconds"] for v in quote.values()]

    # Only the observer stores this matrix. The decoder emits the selected cell.
    targets = held + exposed
    codes = {}
    grid = []
    for a in held:
        row = []
        for b in targets:
            inspection = prices("fit", a, b)
            placement = prices("join" if b in held else "snap", a, b)
            cell = tuple((inspection or [None]) + (placement or [None, None]))
            row.append(codes.setdefault(cell, len(codes)))
        grid.append(row)
    checks = [[a, b, prices("check", a, b)[0]] for pair in seams for a, b in (pair, pair[::-1])]
    splits = {}
    for shard in dict.fromkeys(f.split(".")[0] for f in held):
        quoted = prices("split", shard)
        if quoted:
            splits[shard] = quoted[0]
    sheet = dict(rows=held, columns=targets, price_codes=list(codes), grid=grid,
                 check_s=checks, split_s=splits)
    # Normalize tuples here so that a loaded ledger exactly reproduces an observation.
    table._solo_prices = json.loads(json.dumps(sheet))
    table._solo_price_key = key
    return table._solo_prices


def compact_history(history):
    """Columnar representation of every record. Turn order and clock gaps remain available."""
    records = history["records"]
    commands = [row["command"] for row in records]
    events = [event for row in records for event in row["events"]]
    command_keys = sorted({k for cmd in commands for k in cmd})
    event_keys = sorted({k for e in events for k in e})
    def pack(item, keys):
        return [item.get(k) for k in keys]
    return {**history, "command_columns": command_keys, "event_columns": event_keys,
            "records": [[pack(row["command"], command_keys),
                         [pack(e, event_keys) for e in row["events"]]] for row in records]}


def model_view(observation):
    if observation.get("messaging_revision") == 2:
        from .messaging import compact_history as thread_history
        wire = dict(observation, action_history=thread_history(observation["action_history"], runs=observation.get("decision_revision") == 2))
        if wire.get("interface_revision") == 3:
            # Keep the stable prefix reusable by the runner. Ordering must be
            # canonical even when the verifier reconstructs a compact packet.
            last = ("page", "worksheet", "peer_readings", "earlier_messages", "recent_events",
                    "action_history", "simulated_seconds", "turns_including_this_one",
                    "team_proposals_remaining", "team_progress", "latest_result")
            stable = ("agent", "neighbours", "strategy", "scoring", "iteration", "group_size",
                      "memory_condition", "single_attempt", "fit_noise", "held", "on_vase")
            middle = sorted(wire.keys() - set(stable) - set(last))
            return {k: wire[k] for k in (*stable, *middle, *last) if k in wire}
        return wire
    if not observation.get("combined_solo_turn"):
        return observation
    return {**{k:v for k,v in observation.items() if k != "price_sheet"},
            "action_history": compact_history(observation["action_history"])}


def sheet_prices(sheet, command):
    """Look up the exact quoted seconds for this command in the observer ledger."""
    verb, a, b = command["action"], command["source"], command.get("target")
    if verb == "split":
        return [sheet["split_s"][a]]
    if verb == "check":
        return [next(ms for x, y, ms in sheet["check_s"] if (x, y) == (a, b))]
    index = sheet["grid"][sheet["rows"].index(a)][sheet["columns"].index(b)]
    triple = sheet["price_codes"][index]
    return triple[:1] if verb == "inspect_edges" else triple[1:]


def priced_schema(observation, schema):
    """Generate the exact price after the selected operand and before execute, within one reply."""
    from copy import deepcopy
    sheet = observation["price_sheet"]
    variants = []
    rows = {a:i for i, a in enumerate(sheet["rows"])}
    columns = {b:i for i, b in enumerate(sheet["columns"])}
    checks = {(a,b):seconds for a,b,seconds in sheet["check_s"]}
    for base in schema["anyOf"]:
        props = base["properties"]
        op = props["action"]["const"]
        for a in props["source"]["enum"]:
            branch = deepcopy(base)
            fields = branch["properties"]
            fields["source"] = {"const": a}
            if op == "split":
                if a not in sheet["split_s"]:
                    continue
                fields["source"] = {"const": f"{a}|{sheet['split_s'][a]}"}
            else:
                tokens = []
                for b in props["target"]["enum"]:
                    if op == "check":
                        values = [checks.get((a,b))]
                    else:
                        code = sheet["grid"][rows[a]][columns[b]]
                        triple = sheet["price_codes"][code]
                        values = triple[:1] if op == "inspect_edges" else triple[1:]
                    if all(value is not None for value in values):
                        tokens.append("|".join([b, *map(str, values)]))
                if not tokens:
                    continue
                fields["target"] = {"type":"string", "enum":tokens}
            variants.append(branch)
    return {"anyOf": variants}


def decode_reply(wire):
    """Strip the decoder-supplied price from the public ID. Keep the exact wire in the audit."""
    key = "source" if wire.get("action") == "split" else "target"
    fields = list(wire)
    if key not in wire or "execute" not in wire or "attached_after" not in wire:
        raise ValueError("incomplete combined reply")
    if fields.index(key) >= min(fields.index("execute"), fields.index("attached_after")):
        raise ValueError("combined reply authorized before its price")
    operand, *prices = wire[key].split("|")
    if not prices:
        raise ValueError("selected operand lacks a quoted price")
    return {**wire, key: operand}
