"""One game, from opening to durable replay and independent reconstruction."""

from collections import Counter
from pathlib import Path

from .audit import audit
from .controllers import scripted
from .engine import Game
from .journal import Journal
from .keys import derive, digest


def decision_seed(seed, actor, view):
    # Common address for the same actor/opportunity, independent of opponents'
    # call counts or order. UINT32_MAX means 'choose a random seed' in llama.cpp.
    return derive(seed, "decision", actor, view["step"]) % (2**32 - 1)


def play(path: Path, manifest, puzzle, graph, *, model=None, verify=False, expected=None):
    """Manifest contains the frozen rules, policy, model identity and assignment.

    Always re-run the reducer from zero on resume. Only a never-dispatched
    decision can call the controller. Verification never needs a server.
    """
    cfg = manifest["rules"]
    policy = manifest["controller"]
    live = policy == "model"
    if live and not verify and (model is None or digest(model.identity) != digest(manifest["model"])):
        raise ValueError("model identity changed")
    game = Game(puzzle, graph, cfg)
    senders, forwarded = set(), set()
    initially_open = game.opened.copy()
    actionable = set()
    counts = Counter()
    packets = {}

    # A native model must fit the entire opening before any player generates.
    # Controllers implementing only decide() retain their single-call API.
    staged = (
        live
        and not verify
        and callable(getattr(model, "prepare", None))
        and callable(getattr(model, "infer", None))
    )
    prepared = {}

    def preflight(missing):
        prepared.clear()
        for a, view in missing.items():
            prepared[a] = model.prepare(view, decision_seed(cfg["seed"], a, view))

    def call(a, view):
        if staged:
            return model.infer(prepared[a])
        seed = decision_seed(cfg["seed"], a, view)
        if live:
            return model.decide(view, seed)
        return {"reply": scripted(policy, view, seed)}

    with Journal(path, manifest, read_only=verify) as journal:
        if verify:
            journal.verify(expected)
        while not game.stop:
            views = game.views()
            step = game.step + 1
            results = journal.collect(
                step,
                views,
                None if verify else call,
                workers=manifest["workers"] if live else 1,
                scripted=not live,
                preflight=preflight if staged else None,
            )
            for a, envelope in results.items():
                # Count an opportunity only at an actual decision. A holder
                # must see a fine reading on an exposed face of this shard.
                # Remote readings, hidden joins and pre-opened solo cards do
                # not qualify. Another holder may qualify the shard later.
                readable = game.known[a] - initially_open
                actionable.update(row[1] for row in views[a]["held"] if row[1] in readable)
                if live:
                    from .receipts import validate_receipt

                    validate_receipt(
                        views[a], decision_seed(cfg["seed"], a, views[a]), manifest["model"], envelope
                    )
                    for field in ("input_tokens", "output_tokens"):
                        counts[field] += envelope["metrics"][field]
                elif verify and digest(envelope) != digest(call(a, views[a])):
                    raise ValueError("script decision does not reproduce")
            opened = game.opened.copy()
            frame = game.advance({a: env["reply"] for a, env in results.items()})
            journal.commit(step, frame)
            counts["timely"] += sum(p in game.loose for p in game.opened - opened)
            for d in frame["decisions"]:
                if d["packet"]["kind"] != "none":
                    packets[step, d["actor"]] = d
            for event in frame["completed"]:
                if event["slot"] == "packet":
                    d = packets.pop((event["step"], event["actor"]))
                    senders.add(d["actor"])
                    if d["packet"]["kind"] == "forward":
                        forwarded.add(d["actor"])
                    if d["status"] == "admitted" and d["work"]["kind"] in (
                        "give",
                        "snap",
                        "join",
                        "split",
                        "inspect",
                    ):
                        counts["parallel"] += 1
        summary = game.summary()
        frames = journal.frames()
        audit(puzzle, graph, cfg, frames, summary, journal)
        seal = journal.seal(summary)
        if not verify:
            journal.verify(seal)
        return dict(
            summary,
            seal=seal,
            semantic=journal.semantic_digest(),
            senders=len(senders),
            forwarders=len(forwarded),
            actionable=len(actionable),
            **{k: counts[k] for k in ("parallel", "timely", "input_tokens", "output_tokens")},
        )
