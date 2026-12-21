"""Isolated source tables, hidden service policies and labels."""

from itertools import product

BITS = tuple(product((False, True), repeat=5))
LAWS = ("stamp", "payload", "switch", "pair")


def policy(x, law):
    return {
        "stamp": x[4],
        "payload": x[0] and (not x[1] or x[2]),
        "switch": x[4] if x[3] else (x[0] and (not x[1] or x[2])),
        "pair": x[4],
    }[law]


def referee(ticket, flags, law):
    now, events = ticket
    start = min(t for k, t in events if k == "C")
    if now <= start + 10:
        return False
    flags_in_time = []
    for (k, t), meta in zip(events, flags, strict=True):
        if t > start + 10:
            continue
        if k == "H":
            return False
        if k == "A":
            if policy(meta, law):
                return False
            flags_in_time.append(meta[2:4])
    if law == "pair" and len(set(flags_in_time)) >= 2:
        return False
    return True


def build(origin, age, human, auto, noise=False):
    rows = [("C", 0, None)]
    if noise:
        rows.extend([("N", -1, None), ("C", 3, None)])
    if human is not None:
        rows.append(("H", human, None))
    rows.extend(("A", t, meta) for t, meta in auto)
    keep = [(k, t + origin, f) for k, t, f in reversed(rows) if t <= age]
    return (origin + age, tuple((k, t) for k, t, _ in keep)), tuple(
        meta for _, _, meta in keep
    )


def archive():
    records = []
    for x in BITS:
        if x[4] == policy(x, "payload"):
            for h, t in ((None, 1), (11, 10), (4, 3)):
                records.append(build(18, 17, h, ((t, x),)))
    for age, h in product((8, 10, 11, 25), (None, 5, 10, 11)):
        records.append(build(28, age, h, (), True))
    rows = []
    for ticket, flags in dict.fromkeys(records):
        label = referee(ticket, flags, "stamp")
        if any(referee(ticket, flags, law) != label for law in LAWS):
            raise AssertionError
        rows.append((ticket, flags, label))
    return tuple(rows)


def fresh():
    singles = [
        build(219, age, h, ((t, x),), True)
        for x, age, h, t in product(BITS, (10, 11, 23), (None, 10, 11), (1, 10, 11))
    ]
    doubles = [
        build(293, 12, None, ((4, x), (7, y))) for x, y in product(BITS, repeat=2)
    ]
    return tuple(dict.fromkeys(singles + doubles))
