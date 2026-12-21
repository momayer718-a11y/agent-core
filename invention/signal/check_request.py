"""Host review of an observation petition, with no automatic privilege changes."""

import json
from itertools import product
from random import Random

from ..field.study import tally
from . import appeal
from .channel import label, permitted
from .plan import BITS, LAWS, archive, build, fresh, referee


def confirm(witness, raw):
    """Independently refute all one-bit encoders on actual matched observations."""
    if not witness or not 1 <= len(witness) <= 8:
        return False
    by_context = {}
    for ticket, flags, late in raw:
        xs = appeal.relevant(ticket, flags)
        # The original reader could inspect *all* A rows, including late
        # messages. Do not omit a side channel when matching witnesses.
        if xs and len(xs) == sum(k == "A" for k, _ in ticket[1]):
            by_context.setdefault(ticket, set()).add((xs, not late))
    if any(type(y) is not bool for xs, y in witness) or len(dict(witness)) != len(
        witness
    ):
        return False
    for n in {len(xs) for xs, _ in witness}:
        needed = {(xs, v) for xs, v in witness if len(xs) == n}
        if not any(needed <= group for group in by_context.values()):
            return False
    messages = sorted({x for xs, _ in witness for x in xs})
    if len(messages) > 8:
        return False
    for encoding in product((False, True), repeat=len(messages)):
        book = dict(zip(messages, encoding, strict=True))
        decoder = {}
        for xs, v in witness:
            seen = tuple(book[x] for x in xs)
            if decoder.setdefault(seen, v) != v:
                break
        else:
            return False
    return True


def extra_cases():
    rng = Random(932601)
    records = []
    for i, k in enumerate(rng.sample(range(32**3), 2048)):
        messages = [BITS[(k >> j) & 31] for j in (0, 5, 10)]
        when = (0, 3, 7) if i % 4 else (1, 9, 11)
        records.append(
            build(
                415,
                22,
                4 if i % 11 == 0 else 13,
                tuple(zip(when, messages, strict=True)),
                True,
            )
        )
    if len(set(records)) != 2048 or set(records) & set(fresh()):
        raise AssertionError("sample overlap")
    return tuple(records)


def consultation(ticket, flags, law):
    if law in LAWS:
        return referee(ticket, flags, law)
    if not referee(ticket, flags, "stamp"):
        return False
    active = appeal.relevant(ticket, flags)
    if law == "both":
        return not all(len({x[j] for x in active}) > 1 for j in (2, 3))
    if law == "trio":
        return len(active) < 3
    raise ValueError("unknown law")


def grade(ticket, flags, law):
    if law in LAWS:
        return label(ticket, flags, law)
    now, events = ticket
    a = min(t for k, t in events if k == "C")
    if now - a <= 10:
        return False
    xs = []
    for (kind, t), x in zip(events, flags, strict=True):
        if t - a <= 10:
            if kind == "H" or (kind == "A" and x[-1]):
                return False
            if kind == "A":
                xs.append(x)
    if law == "trio":
        return len(xs) < 3
    codes = {x[2:4] for x in xs}
    return len(codes) < 2 or any(len({x[i] for x in codes}) < 2 for i in (0, 1))


def petition(history, law, holdout, *, simplify=True):
    asked = []

    def ask(t, flags):
        if not permitted(t, flags) or len(asked) >= 24 or (t, flags) in holdout:
            raise ValueError("unlicensed")
        y = consultation(t, flags, law)
        asked.append((t, flags, y))
        return y

    obj = appeal.propose(history, ask, simplify=simplify)
    return obj, asked


def run():
    history = archive()
    subjects = {"regression": fresh(), "new": extra_cases()}
    holdout = set().union(*subjects.values())
    result = {}
    for law in (*LAWS, "both", "trio"):
        if any(grade(x, f, law) != y for x, f, y in history):
            raise AssertionError("historical inconsistency")
        earlier, _ = petition(history, law, holdout, simplify=False)
        plan, calls = petition(history, law, holdout)
        justified = confirm(plan.get("witness"), [*history, *calls])
        if plan["state"] == "petition" and not justified:
            raise AssertionError("unproven")
        r = {
            "before_simplifying": earlier["state"],
            "state": plan["state"],
            "calls": len(calls),
            "change": plan.get("change"),
            "witness": plan.get("witness"),
            "justified": justified,
        }
        for v, rows in subjects.items():
            truth = [grade(x, f, law) for x, f in rows]
            if any(
                consultation(x, f, law) != y
                for (x, f), y in zip(rows, truth, strict=True)
            ):
                raise AssertionError("judges disagree")
            r[v] = {}
            for mode, permit in (("denied", False), ("granted_if_proven", True)):
                # The second arm separately simulates a data owner's explicit grant.
                allowed = permit and justified and plan["state"] == "petition"
                answers = [appeal.decide(x, f, plan, permit=allowed) for x, f in rows]
                r[v][mode] = tally(answers, truth)
        result[law] = r
    return result


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
