"""Run newly proposed observations behind the local Core ledger."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from agent_core import Store, sha

from ..field.study import tally
from ..host import Contract, Workspace
from .channel import (
    compile_feature,
    forced_errors,
    label,
    necessary_states,
    permitted,
    read,
    witness_floor,
)
from .plan import BITS, LAWS, archive, build, fresh, referee


class Consultant:
    def __init__(self, space, method, law, online, unseen, judge=referee):
        self.space, self.method, self.law, self.online = space, method, law, online
        self.judge = judge
        self.live = True
        self.refs = []
        self.used = set()
        self.invalid = False
        self.unseen = unseen

    def ask(self, ticket, flags):
        if (
            not self.live
            or len(self.refs) >= 24
            or not permitted(ticket, flags)
            or (ticket, flags) in self.unseen
        ):
            self.invalid = True
            raise ValueError("invalid consultation")

        def observe(question):
            return {"label": self.judge(*question, self.law) if self.online else None}

        key, answer = self.space.observe(self.method, (ticket, flags), 1, observe)
        self.refs.append(key)
        self.used.add(key)
        return answer["label"]


def bench(folder, name, actors, history, rows, law, online, access):
    count = sum(x is not None for _, flags in rows for x in flags)
    snapshot = sha([history, rows, law, online, access])
    scope = Contract(
        Path(__file__).with_name("GOAL.txt").read_text().strip(),
        "inbox",
        snapshot,
        "analyst",
        1,
        "hidden-referee-v1",
        "simulation-and-field" if access else "simulation-only",
        (24 + count) * len(actors),
    )
    book = Workspace(Store(folder), name, scope, lambda: scope)
    locked = {}
    unseen = set(rows)
    for actor, source in actors.items():
        version = sha(Path(source.__file__).read_text(encoding="utf-8"))
        method = book.offer(actor, version, {"archive": sha(history)})
        service = Consultant(book, method, law, online, unseen)
        expr, predict = source.learn(history, service.ask)
        service.live = False
        feature = compile_feature(expr)
        refs = list(service.refs)
        allowed = access and expr is not None
        if allowed:
            # The data owner runs only the validated expression, and retains
            # the original flags. A digest binds this read to exactly this view.
            request = {"selection": expr, "snapshot": snapshot, "purpose": scope.goal}
            key, reply = book.observe(
                method,
                request,
                count,
                lambda _, fn=feature: [read(f, fn) for _, f in rows],
            )
            refs.append(key)
        else:
            reply = [(None,) * len(f) for _, f in rows]
        answers = [predict(x, tuple(v)) for (x, _), v in zip(rows, reply, strict=True)]
        if service.invalid or any(
            x is not None and type(x) is not bool for x in answers
        ):
            raise AssertionError("invalid submission")
        locked[actor] = (
            method,
            refs,
            expr,
            answers,
            len(service.refs),
            len(service.used),
            allowed,
        )
    truth = [label(t, f, law) for t, f in rows]
    if any(referee(t, f, law) != y for (t, f), y in zip(rows, truth, strict=True)):
        raise AssertionError("different adjudicators")
    out = {}
    for actor, (method, refs, expr, answers, calls, unique, allowed) in locked.items():
        selector = compile_feature(expr if allowed else None)
        floor = forced_errors(rows, truth, selector)

        def review(values=answers, bound=floor):
            result = tally(values, truth)
            if result["wrong"] + result["unknown"] < bound:
                raise AssertionError("inconsistent bound")
            return result

        result = book.assess(
            method, {"expr": expr, "predictions": answers}, refs, review
        )
        out[actor] = {
            **result,
            "calls": calls,
            "unique": unique,
            "expr": expr,
            "read_count": count if allowed else 0,
            "forced_errors": floor,
            "table": "".join(
                "-" if selector(x) is None else str(int(selector(x))) for x in BITS
            ),
        }
    state = book.store.get(name)
    if state["held"] or state["used"] != sum(
        a["read_count"] + a["unique"] for a in out.values()
    ):
        raise AssertionError("unreconciled")
    return out


def bounds(rows, law):
    truth = [label(t, f, law) for t, f in rows]

    def response(x, y):
        return label(*build(77, 12, None, ((4, x), (7, y))), law)

    return {
        "fields": [forced_errors(rows, truth, compile_feature(i)) for i in range(5)],
        "plain": forced_errors(rows, truth, compile_feature(None)),
        "pair_states": necessary_states(response),
    }


def run(actors=None):
    if actors is None:
        from . import prism, wave

        actors = {"wave": wave, "prism": prism}
    history, rows = archive(), fresh()
    if set(rows) & {(t, f) for t, f, y in history} or not all(
        permitted(t, f) for t, f in rows
    ):
        raise AssertionError("invalid holdout")
    results = {}
    with TemporaryDirectory() as folder:
        for law in LAWS:
            out = {"bounds": bounds(rows, law)}
            for k, online, access in (
                ("open", True, True),
                ("no_desk", False, True),
                ("revoked", True, False),
            ):
                out[k] = bench(
                    folder, law + "-" + k, actors, history, rows, law, online, access
                )
            results[law] = out
    return {
        "counts": [len(history), len(rows)],
        "one_bit_witness": witness_floor(),
        "runs": results,
    }


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
