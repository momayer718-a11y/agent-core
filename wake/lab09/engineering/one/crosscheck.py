"""Exhaustive small grant histories with a separate grouped, sorted oracle."""

from collections import Counter, defaultdict
from csv import writer
from io import StringIO
from itertools import product
from json import dumps

from authority import check

TARGET = ("worker", "post", "line-1")
REASONS = ("no_grant", "stale_epoch", "future_epoch", "conflict", "revoked", "granted")


def record(scope, epoch, flag):
    return {"principal": scope[0], "action": scope[1], "item": scope[2],
            "epoch": epoch, "active": flag}


def alphabet():
    rows = [record(TARGET, epoch, flag) for epoch in (1, 2, 3) for flag in (False, True)]
    for field in range(3):
        other = list(TARGET)
        other[field] += "-other"
        rows.extend([record(other, 4, True), record(other, 5, False)])
    return rows


def oracle(rows):
    by_scope = defaultdict(lambda: defaultdict(list))
    for row in rows:
        key = tuple(row[field] for field in ("principal", "action", "item"))
        by_scope[key][row["epoch"]].append(row["active"])
    history = sorted(by_scope[TARGET].items(), reverse=True)
    for query in range(1, 6):
        if not history:
            yield "no_grant"
            continue
        latest, values = history[0]
        if query == latest:
            if all(values):
                yield "granted"
            elif any(values):
                yield "conflict"
            else:
                yield "revoked"
        else:
            yield "stale_epoch" if query < latest else "future_epoch"


def decision_table():
    out = StringIO()
    table = writer(out, lineterminator="\n")
    table.writerow(("length", "request", *REASONS, "checks"))
    records = alphabet()
    total = 0
    for size in range(5):
        counts = [Counter() for _ in range(5)]
        for digits in product(range(12), repeat=size):
            rows = [records[i] for i in digits]
            original = dumps(rows)
            for epoch, expected in enumerate(oracle(rows), 1):
                got = check(rows, *TARGET, epoch)
                want = {"allowed": expected == "granted", "reason": expected}
                if got != want or type(got["allowed"]) is not bool or dumps(rows) != original:
                    raise ValueError(("decision or input changed", digits, epoch, want, got))
                counts[epoch-1][expected] += 1
            total += 5
        for epoch, c in enumerate(counts, 1):
            table.writerow((size, epoch, *(c[key] for key in REASONS), sum(c.values())))
    if total != 113105:
        raise ValueError("incomplete comparison")
    return out.getvalue()


def recovery_example():
    old = record(TARGET, 1, True)
    revoked = record(TARGET, 2, False)
    renewed = record(TARGET, 3, True)
    examples = (
        ("complete_before", [old], 1, "granted"),
        ("partial_after", [old], 1, "granted"),
        ("full_after", [old, revoked], 1, "stale_epoch"),
        ("revocation_itself", [old, revoked], 2, "revoked"),
        ("replayed_old", [revoked, old, old], 1, "stale_epoch"),
        ("new_authority_old_request", [old, revoked, renewed], 1, "stale_epoch"),
        ("new_authority_new_request", [old, revoked, renewed], 3, "granted"),
    )
    out = StringIO()
    table = writer(out, lineterminator="\n")
    table.writerow(("case", "epochs", "request", "allowed", "reason"))
    for case, rows, epoch, expected in examples:
        got = check(rows, *TARGET, epoch)
        if got != {"allowed": expected == "granted", "reason": expected}:
            raise ValueError(("recovery example disagrees", case, got))
        marks = ".".join(str(row["epoch"])+("Y" if row["active"] else "N") for row in rows)
        table.writerow((case, marks, epoch, int(got["allowed"]), got["reason"]))
    return out.getvalue()


def outputs():
    return {"decisions.csv": decision_table(), "recovery.csv": recovery_example()}


if __name__ == "__main__":
    for name, content in outputs().items():
        print(name)
        print(content, end="")
