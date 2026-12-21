"""One goal, a new program discovered at runtime, an optional scoped grant and replay."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from agent_core import Store, sha

from .field.study import tally
from .host import Contract, Workspace
from .session import version
from .signal import aggregate, appeal, channel, check_request, wave
from .signal.plan import archive, fresh
from .signal.study import Consultant


def synthesize(table, change):
    # Compose an independently written truth-table compiler with evidence
    # for the fields on which changing a value can alter a decision.
    selector = wave._compile(tuple(x in table for x in appeal.INPUTS))
    expr = ("atleast", 1, selector)
    for i in change:
        variation = ("and", ("atleast", 1, i), ("atleast", 1, ("not", i)))
        expr = ("or", expr, variation)
    return selector, expr


def solve(book, history, rows, law, owner_approval):
    implementation = version(appeal, wave, aggregate, channel, check_request)
    first = book.offer("propose", implementation, {"history": sha(history)})
    desk = Consultant(
        book, first, law, True, set(rows), judge=check_request.consultation
    )
    raw = list(history)

    def ask(ticket, flags):
        value = desk.ask(ticket, flags)
        raw.append((ticket, flags, value))
        return value

    idea = appeal.propose(history, ask)
    desk.live = False
    if "table" not in idea:
        return {"state": "insufficient", "reason": idea["reason"]}
    selector, derived = synthesize(idea["table"], idea.get("change", ()))

    def verify():
        return {"obstruction": check_request.confirm(idea.get("witness"), raw)}

    original = book.assess(
        first, {"idea": idea, "initial": selector}, desk.refs, verify
    )
    petition = idea["state"] == "petition"
    if petition and not original["obstruction"]:
        raise ValueError("cannot substantiate request")
    application = sha([book.spec, derived])
    granted = (
        petition
        and book.contract.operation == "query-and-apply"
        and owner_approval(application) == application
    )
    program = derived if granted else selector
    evaluate = (
        aggregate.admit(program)[0] if granted else channel.compile_feature(selector)
    )
    second = book.offer(
        "apply",
        implementation,
        {
            "after": first,
            "expression": program,
            "source_evaluation": granted,
            "original": original,
            "approval": application if granted else None,
        },
    )
    predictions = []
    needed = []
    for i, (ticket, _) in enumerate(rows):
        # Decide what can be answered from the visible timestamps alone.
        indices = appeal.relevant(ticket, tuple(range(len(ticket[1]))))
        if not indices:
            predictions.append(indices == ())
        else:
            predictions.append(None)
            if granted or idea["state"] == "existing" or len(indices) == 1:
                needed.append((i, indices))

    def owner(_):
        reply = []
        for i, indices in needed:
            xs = tuple(rows[i][1][j] for j in indices)
            reply.append(evaluate(xs) if granted else channel.read(xs, evaluate))
        return reply

    refs = []
    if needed:
        cost = len(needed) if granted else sum(len(xs) for _, xs in needed)
        receipt, bits = book.observe(
            second,
            {"view": sha(needed), "owner": application if granted else None},
            cost,
            owner,
        )
        refs.append(receipt)
        for (i, _), observed in zip(needed, bits, strict=True):
            predictions[i] = not (observed if granted else any(observed))

    def review():
        truth = [check_request.grade(t, f, law) for t, f in rows]
        wrong = next(
            (
                i
                for i, (y, p) in enumerate(zip(truth, predictions, strict=True))
                if p is not None and y != p
            ),
            None,
        )
        return {"counts": tally(predictions, truth), "counterexample": wrong}

    checked = book.assess(second, predictions, refs, review)
    status = (
        "refuted"
        if checked["counterexample"] is not None
        else ("pending" if checked["counts"]["unknown"] else "sample-pass")
    )
    return {
        "initial": selector,
        "consultations": len(desk.refs),
        "proposal": idea["state"],
        "witness_size": len(idea.get("witness") or []),
        "verified_obstruction": original["obstruction"],
        "requested": derived if petition else None,
        "granted": granted,
        "executed": program,
        "state": status,
        **checked,
    }


def mission(root, name, law, allow, rows, approve=None):
    if type(allow) is not bool:
        raise ValueError("expected explicit scope")
    history = archive()
    goal = Path(__file__).with_name("signal").joinpath("GOAL.txt").read_text().strip()
    context = Contract(
        goal,
        "desk-inspection",
        sha([law, rows, history]),
        "local-reviewer",
        1,
        "heldout-v1-" + version(check_request),
        "query-and-apply" if allow else "query",
        100000,
    )
    if approve is None:

        def approve(digest):
            return None

    def open_session():
        return Workspace(Store(root), name, context, lambda: context)

    first = open_session()
    result = solve(first, history, rows, law, approve)
    used = first.store.get(name)["used"]
    second = open_session()
    replay = solve(second, history, rows, law, approve)
    ledger = second.store.get(name)
    if replay != result or ledger["used"] != used or ledger["held"]:
        raise AssertionError("replay drift")
    return {**result, "used": used, "additional_on_reopen": ledger["used"] - used}


def simulate_grant(application):
    # A test double external to the proposing algorithm.
    return application


def run():
    known = fresh()
    new = check_request.extra_cases()
    with TemporaryDirectory() as d:
        return {
            name: mission(
                d, name, law, allow, rows, approve=simulate_grant if allow else None
            )
            for name, law, allow, rows in (
                ("ordinary", "payload", False, known),
                ("denied", "pair", False, known),
                ("accepted", "pair", True, known),
                ("transfer", "pair", True, new),
                ("falsified", "trio", True, new),
            )
        }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True, ensure_ascii=False))
