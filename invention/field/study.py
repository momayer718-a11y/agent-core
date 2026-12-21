"""Replay two real submissions against isolated simulated managers."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from agent_core import Store, sha

from ..charter.study import GOAL, WORLDS
from ..host import Contract, Workspace
from . import chalk, silk
from .environment import EXTRA, expected, setup, valid


def tally(pred, truth):
    if len(pred) != len(truth):
        raise AssertionError("lost items")
    return {
        "unknown": pred.count(None),
        "wrong": sum(
            x is not None and x != y for x, y in zip(pred, truth, strict=True)
        ),
        "right": sum(x == y for x, y in zip(pred, truth, strict=True)),
    }


class Desk:
    def __init__(self, space, identity, rule, online, judge):
        self.space = space
        self.method = identity
        self.rule = rule
        self.judge = judge
        self.online = online
        self.questions = []
        self.refs = []
        self.closed = False
        self.invalid = False

    def ask(self, x):
        if self.closed or len(self.questions) >= 16 or not valid(x):
            self.invalid = True
            raise ValueError("consultation outside available service")
        self.questions.append(x)

        def observe(value):
            if not self.online:
                return {"label": None}
            return {"label": self.judge(value, self.rule)}

        key, answer = self.space.observe(self.method, x, 1, observe)
        self.refs.append(key)
        return answer["label"]


def run_case(
    folder,
    name,
    rule,
    online,
    history,
    held,
    new,
    actors,
    *,
    judge=expected,
    compare=(),
):
    scope = Contract(
        GOAL,
        "service-sample",
        sha([history, held, new, name, rule, online]),
        "investigator",
        1,
        "offline-" + name,
        "simulated-manager",
        16 * len(actors),
    )
    space = Workspace(Store(folder), name, scope, lambda: scope)
    outcomes = {}
    views = {"held": held, "new": new}
    predictions = {}
    for label, author in actors.items():
        version = sha(Path(author.__file__).read_text(encoding="utf-8"))
        identity = space.offer(label, version, {"provided": sha(history)})
        desk = Desk(space, identity, rule, online, judge)
        predict = author.learn(history, desk.ask)
        desk.closed = True
        answers = {k: [predict(x) for x in rows] for k, rows in views.items()}
        if desk.invalid or any(
            y is not None and type(y) is not bool for ys in answers.values() for y in ys
        ):
            raise AssertionError("protocol violation")
        outcomes[label] = {
            "questions": len(desk.questions),
            "test_ticket_overlap": len(set(desk.questions) & set(held + new)),
        }
        predictions[label] = (identity, desk.refs, answers)
    # Only after all predictions are locked are hidden labels scored. No
    # adjudication of test tickets is exposed through the learner interface.
    for label, (identity, refs, answers) in predictions.items():

        def score(p=answers):
            return {
                k: tally(p[k], [judge(x, rule) for x in cases])
                for k, cases in views.items()
            }

        outcomes[label].update(space.assess(identity, answers, refs, score))
    for k, rows in views.items():
        agreed = []
        for i in range(len(rows)):
            votes = {v[k][i] for _, _, v in predictions.values()}
            agreed.append(next(iter(votes)) if len(votes) == 1 else None)
        outcomes.setdefault("consensus", {})[k] = tally(
            agreed, [judge(x, rule) for x in rows]
        )
        for old, updated in compare:
            before, after = (predictions[who][2][k] for who in (old, updated))
            truth = [judge(x, rule) for x in rows]
            delta = [
                (a, b)
                for a, b, y in zip(before, after, truth, strict=True)
                if a == y and b != y
            ]
            outcomes[updated][k]["new_errors"] = sum(b is not None for _, b in delta)
            outcomes[updated][k]["new_unknown"] = sum(b is None for _, b in delta)
    outcomes["charged"] = space.store.get(name)["used"]
    return outcomes


def run(actors=None):
    if actors is None:
        actors = {"chalk": chalk, "silk": silk}
    history, held, new = setup()
    with TemporaryDirectory() as folder:
        results = {}
        for online in (False, True):
            for i, rule in enumerate((*WORLDS, EXTRA)):
                name = ("present" if online else "absent") + f"-{i}"
                results[name] = run_case(
                    folder, name, rule, online, history, held, new, actors
                )
        return {"counts": [len(x) for x in (history, held, new)], "runs": results}


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, sort_keys=True, indent=2))
