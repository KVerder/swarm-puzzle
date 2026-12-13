from swarm.action_history import ActionHistory


def test_hundreds_of_commands_are_available_in_order_with_cost_and_feedback():
    history = ActionHistory()
    for i in range(301):
        pair = ["1.0", "2.0"] if i == 0 else ["3.0", "4.0"]
        reply = dict(action="fit", source=pair[0], target=pair[1], _audit={"private": True})
        identity = dict(agent=0, decision_id=f"0.0.{i+1}")
        history.record("decision", dict(**identity, reply=reply, time=i * 0.5))
        history.record("completed", dict(**identity, kind="fit", pair=pair, duration=0.5, result=0.1,
                                         clean=0.09, motion={"target_pose": "hidden"}))
    view = history.view(0)
    assert view["order"] == [[0, 1], [1, 300]]
    assert view["comparisons"] == 301 and view["distinct_compared_pairs"] == 2
    first = view["records"][0]
    assert first == {"command": {"action": "fit", "source": "1.0", "target": "2.0"},
                     "events": [{"kind": "fit", "pair": ["1.0","2.0"], "result": 0.1, "duration": 0.5}]}
    assert view["start_exceptions_s"] == []
    assert history.view(1)["turns"] == 0


def test_rejections_and_delayed_completions_stay_with_actor_and_original_command():
    history = ActionHistory()
    history.record("decision", dict(agent=0, decision_id="a", time=0, reply={"action":"message","message":"hello"}))
    history.record("decision", dict(agent=1, decision_id="b", time=1, reply={"action":"snap"}))
    history.record("rejected", dict(agent=1, reason="choose a held face"))
    history.record("completed", dict(agent=0, decision_id="a", kind="message", recipients=[1], duration=.05))
    assert history.view(0)["records"][0]["events"] == [{"kind":"message","recipients":[1],"duration":.05}]
    assert history.view(1)["records"][0] == {"command":{"action":"snap"},"events":[{"status":"rejected","reason":"choose a held face"}]}
