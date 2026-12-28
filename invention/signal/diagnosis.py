"""Post-unsealing representability checks. Never used by a learner."""

import json
from itertools import groupby

from .aggregate import admit, eligible, order_floor
from .arena import cases, judge
from .check_request import confirm


def order_witness(rows):
    # Choose witnesses from the actual holdout, not from unrelated generated facts.
    public_single = None
    singles = {}
    pairs = {}
    for (ticket, flags), late in rows:
        if len(ticket[1]) == 2:
            if public_single is None:
                public_single = ticket
            if ticket == public_single:
                singles[eligible(ticket, flags)[0]] = not late
        if len(ticket[1]) == 3 and len(eligible(ticket, flags)) == 2:
            pairs[ticket, eligible(ticket, flags)] = not late
    if len(singles) != 32:
        raise AssertionError("no common singleton table")
    for (ticket, (x, y)), v in pairs.items():
        if singles[x] != singles[y] or pairs.get((ticket, (y, x))) is not (not v):
            continue
        z = next(row for row in singles if singles[row] != singles[x])
        evidence = [((item,), singles[item]) for item in (x, y, z)]
        evidence.extend([((x, y), v), ((y, x), not v)])
        if confirm(evidence, [(t, f, late) for (t, f), late in rows]):
            return {
                "single": public_single,
                "pair": ticket,
                "validity_evidence": evidence,
            }
    raise AssertionError("no verified witness")


def scan(ticket, flags):
    # An additional operator in a diagnostic, assuming the specification is known.
    # Ascending time, sends before seals for equal timestamps.
    start = min(t for k, t in ticket[1] if k == "C")
    stream = sorted(
        (t, row)
        for (_, t), row in zip(ticket[1], flags, strict=True)
        if row is not None and t <= start + 10
    )
    seen = False
    for _, records in groupby(stream, key=lambda p: p[0]):
        group = list(records)
        seen = seen or any(x[0] for _, x in group)
        if seen and any(x[4] for _, x in group):
            return True
    return False


def run():
    rows = cases()
    # W07 needs a veto. This uses the exact language frozen before unsealing.
    positive = ("atleast", 1, ("and", 0, 4))
    reject = ("atleast", 1, ("and", 0, ("and", 2, ("not", 4))))
    veto = ("and", positive, ("not", reject))
    evaluate, nodes = admit(veto)

    def mismatches(law, op):
        n = 0
        for t, f in rows:
            now, events = t
            end = min(at for k, at in events if k == "C") + 10
            late = (
                now > end
                and not any(k == "H" and at <= end for k, at in events)
                and not op(t, f)
            )
            n += late != judge(t, f, law)
        return n

    data = [(pair, judge(*pair, "W08")) for pair in rows]
    return {
        "n": len(rows),
        "veto_size": nodes,
        "veto_errors": mismatches("W07", lambda t, f: evaluate(eligible(t, f))),
        "time_sensitive_errors": mismatches("W08", scan),
        "counting_minimum_errors": order_floor(rows, [v for _, v in data]),
        "shared_obstruction": order_witness(data),
    }


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
