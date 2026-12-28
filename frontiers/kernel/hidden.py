"""Negative control. Replay is unsound if the method reads hidden state."""

import json
from tempfile import TemporaryDirectory

from agent_core import Store
from frontiers.context_os import Snapshot
from frontiers.kernel.program import pulse
from frontiers.kernel.runtime import Kernel, Rule


def exercise(store, mode, change_source, start):
    visible = mode == "declared"
    route = start

    def select(read, context):
        # A hidden file or a live user preference has the same problem.
        # Receiving a prior answer can mask a changed routing criterion.
        for key in ("left", "right"):
            if key in current:
                return read(key)
        return read(context["route"] if visible else route)

    def response(name, packet):
        nonlocal current
        current = packet["answers"]
        if name == "root":
            return pulse(select, packet)
        return {"answer": packet["context"][name]}

    current = {}
    keys = ("left", "right")
    rules = {k: Rule(k, (k,)) for k in keys}
    rules["root"] = Rule(
        "coordinator",
        ("route",) if visible else (),
        permits=keys,
        replay_prefix=mode in ("declared", "hidden_prefix"),
        opaque=mode == "guarded",
    )
    modes = {k: [k] for k in keys}
    modes["coordinator"] = ["route"]
    k = Kernel(
        store,
        f"{mode}-{change_source}-{start}",
        rules,
        lambda n, p, a: response(n, p) == {"answer": a},
        policy=mode,
    )
    for epoch in (0, 1):
        if epoch:
            route = "right" if route == "left" else "left"
        data = {"left": "L", "right": "R", "route": route}
        if change_source and epoch:
            data[start] += "2"
        k.install(Snapshot("lab", "sample", data), modes, previous=epoch)
        while (state := k.inspect())["ready"]:
            name = state["ready"][0]
            turn = k.claim(rules[name].role, name)
            k.settle(turn, response(name, turn.packet))
        if state["state"] != "proposed":
            raise AssertionError(state)
        if epoch == 0 and state["proposal"] != data[route]:
            raise AssertionError("bad initial state")
    return state["proposal"] != data[route]


def study():
    results = {}
    with TemporaryDirectory() as folder:
        store = Store(folder)
        for mode in ("restart", "hidden_prefix", "declared", "guarded"):
            for change in (False, True):
                results[mode + ("/route_and_value" if change else "/route_only")] = sum(
                    exercise(store, mode, change, name) for name in ("left", "right")
                )
    return results


if __name__ == "__main__":
    print(json.dumps(study(), indent=2))
