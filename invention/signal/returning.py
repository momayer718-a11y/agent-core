"""Paired second wave. A separately scoped simulated grant, never inherited."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from agent_core import Store, sha

from ..field.study import tally
from ..host import Contract, Workspace
from .aggregate import admit, eligible, order_floor
from .channel import compile_feature, read
from .later import TESTS, desk, independent, unseen
from .plan import archive, fresh
from .study import Consultant


def compare(folder, name, law, history, groups, actors, *, grant):
    rows = groups["known"] + groups["new"]
    exposed = set(rows)
    qcount = sum(x is not None for _, f in rows for x in f)
    snapshot = sha([law, history, rows, grant])
    rights = "desk+owner" if grant else "desk"
    scope = Contract(
        Path(__file__).with_name("GOAL.txt").read_text().strip(),
        "source-review",
        snapshot,
        "delegate",
        1,
        "separate-check",
        rights,
        (24 + len(rows) + qcount) * len(actors),
    )
    book = Workspace(Store(folder), name, scope, lambda: scope)
    pending = {}
    for actor, (source, aggregate) in actors.items():
        method = book.offer(
            actor,
            sha(Path(source.__file__).read_text()),
            {"format": "bag" if aggregate else "one"},
        )
        service = Consultant(book, method, law, True, exposed, judge=desk)
        expr, predict = source.learn(history, service.ask)
        service.live = False
        refs = list(service.refs)
        if aggregate:
            fn, nodes = admit(expr)
        else:
            fn, nodes = compile_feature(expr), None

        def owner(_, evaluate=fn, bag=aggregate):
            return [
                evaluate(eligible(t, f)) if bag else read(f, evaluate) for t, f in rows
            ]

        enabled = book.contract.operation == "desk+owner" and expr is not None
        used = 0
        if enabled:
            used = len(rows) if aggregate else qcount
            key, data = book.observe(
                method,
                {"expression": expr, "snapshot": snapshot, "aggregate": aggregate},
                used,
                owner,
            )
            refs.append(key)
        else:
            data = [None if aggregate else (None,) * len(f) for _, f in rows]
        values = [
            predict(t, v if aggregate else tuple(v))
            for (t, _), v in zip(rows, data, strict=True)
        ]
        if service.invalid or any(
            x is not None and type(x) is not bool for x in values
        ):
            raise AssertionError("invalid action")
        info = {
            "questions": len(service.refs),
            "program": sha(expr),
            "nodes": nodes,
            "observations": used,
        }
        pending[actor] = (method, refs, values, info)
    truth = {k: [independent(t, f, law) for t, f in g] for k, g in groups.items()}
    for k, g in groups.items():
        if any(desk(t, f, law) != y for (t, f), y in zip(g, truth[k], strict=True)):
            raise AssertionError("verifier disagreement")
    result = {"order_floor": order_floor(groups["new"], truth["new"])}
    cut = len(groups["known"])
    for actor, (method, refs, values, info) in pending.items():

        def score(pred=values):
            return {
                "known": tally(pred[:cut], truth["known"]),
                "new": tally(pred[cut:], truth["new"]),
            }

        conclusion = book.assess(
            method, {"version": info["program"], "answer": values}, refs, score
        )
        result[actor] = {**info, **conclusion}
        if (
            actors[actor][1]
            and conclusion["new"]["wrong"] + conclusion["new"]["unknown"]
            < result["order_floor"]
        ):
            raise AssertionError("impossible result")
    if book.store.get(name)["held"] or (
        not grant and any(result[a]["observations"] for a in actors)
    ):
        raise AssertionError("unresolved or unauthorized")
    return result


def run():
    from . import prism, prism_v2, wave, wave_v2

    actors = {
        "wave": (wave, False),
        "prism": (prism, False),
        "wave2": (wave_v2, True),
        "prism2": (prism_v2, True),
    }
    groups = {"known": fresh(), "new": unseen()}
    history = archive()
    outcomes = {}
    with TemporaryDirectory() as folder:
        for law in TESTS:
            outcomes[law] = {}
            for k, grant in (("denied", False), ("approved", True)):
                outcomes[law][k] = compare(
                    folder, law + "-" + k, law, history, groups, actors, grant=grant
                )
            for name in actors:
                if (
                    outcomes[law]["denied"][name]["program"]
                    != outcomes[law]["approved"][name]["program"]
                ):
                    raise AssertionError("different proposals")
    return {"counts": {k: len(g) for k, g in groups.items()}, "runs": outcomes}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
