"""Private, synthetic first-response arena. No learning, I/O, or shared RNG state."""

from itertools import product
from random import Random

LAWS = ("W01", "W02", "W03", "W04", "W05", "W06", "W07", "W08")


def judge(ticket, flags, law):
    """Return True for a violation. Calendar time, array order and IDs are immaterial."""
    if law not in LAWS:
        raise ValueError("unknown law")
    now, events = ticket
    start = min(t for kind, t in events if kind == "C")
    deadline = start + 10
    if now <= deadline:
        return False
    if any(kind == "H" and start <= t <= deadline for kind, t in events):
        return False
    batch = tuple(
        (t, meta)
        for (kind, t), meta in zip(events, flags)
        if kind == "A" and start <= t <= deadline
    )
    if not batch:
        return True

    if law == "W01":
        valid = any(m[0] and (not m[1] or m[2]) for _, m in batch)
    elif law == "W02":
        valid = any(m[4] for _, m in batch)
    elif law == "W03":
        first = min(t for t, _ in batch)
        valid = any(m[0] and m[4] for t, m in batch if t == first)
    elif law == "W04":
        last = max(t for t, _ in batch)
        valid = all(m[0] and (not m[1] or m[4]) for t, m in batch if t == last)
    elif law == "W05":
        valid = any(m[0] for _, m in batch) and any(m[4] for _, m in batch)
    elif law == "W06":
        valid = any(m[0] and m[4] for _, m in batch) or (
            len(batch) >= 2 and any(m[3] for _, m in batch)
        )
    elif law == "W07":
        valid = any(m[0] and m[4] for _, m in batch) and not any(
            m[0] and m[2] and not m[4] for _, m in batch
        )
    else:  # W08. A seal can certify an earlier send or one in its own minute.
        send = min((t for t, m in batch if m[0]), default=deadline + 1)
        seal = max((t for t, m in batch if m[4]), default=start - 1)
        valid = send <= seal
    return not valid


_TYPES = tuple(product((False, True), repeat=5))


def _pack(start, age, rows):
    return (
        (start + age, tuple((k, start + d) for k, d, _ in rows)),
        tuple(m for _, _, m in rows),
    )


def cases():
    """A fixed, law-independent diagnostic battery. See notes.md for strata."""
    rng = Random(7693241)
    out = []
    for i, lag in enumerate((0, 1, 7, 10)):
        for meta in _TYPES:
            rows = (("C", 0, None), ("A", lag, meta))
            out.append(_pack(1200 + 20 * i, 11, rows if i % 2 else rows[::-1]))

    # Constant public skeleton for the complete ordered-pair table.
    for x, y in product(_TYPES, repeat=2):
        out.append(_pack(1300, 16, (("A", 7, y), ("C", 0, None), ("A", 3, x))))

    # Simultaneous delivery at the deadline. Includes duplicate and opposite rows.
    for i, x in enumerate(_TYPES):
        for mask in (0, 1, 2, 4, 8, 16, 17, 31):
            rows = (
                ("A", 10, x),
                ("C", 1, None),
                ("H", 11, None),
                ("A", 10, _TYPES[i ^ mask]),
                ("C", 0, None),
            )
            out.append(_pack(1400, 12, rows))

    # Unsorted retries, correlated duplicates, competing starts, and late shadows.
    sizes = (1,) * 5 + (2,) * 8 + (3,) * 8 + (4,) * 4 + (5,) * 3 + (7, 9, 12, 15)
    for i in range(1024):
        age = rng.randrange(11, 46)
        rows = [("C", 0, None), ("N", rng.randrange(-3, age + 1), None)]
        if rng.randrange(4):
            rows.append(("C", rng.randrange(age + 1), None))
        if rng.randrange(3) == 0:
            rows.append(("H", rng.randrange(11, age + 1), None))
        if rng.randrange(2):
            rows.append(("A", rng.randrange(11, age + 1), rng.choice(_TYPES)))
        attempts = []
        for j in range(sizes[i % len(sizes)]):
            if j and rng.randrange(5) == 0:
                attempts.append(rng.choice(attempts))
            else:
                attempts.append(("A", rng.randrange(11), rng.choice(_TYPES)))
        rows.extend(attempts)
        rng.shuffle(rows)
        out.append(_pack(2000 + 19 * i, age, rows))

    # Four variants for each bit vector, plus four public controls.
    for i, meta in enumerate(_TYPES):
        setups = (
            (0, (("A", 0, meta),)),
            (10, (("A", 10, meta), ("C", 6, None))),
            (11, (("A", 0, meta), ("H", 10, None))),
            (29, (("A", 5, meta), ("H", 0, None), ("H", 11, None))),
            (10, ()),
            (11, (("C", 10, None), ("H", 11, None))),
            (17, (("A", 11, meta), ("C", 6, None))),
            (17, (("H", 10, None), ("A", 12, meta))),
        )
        for j, (age, extra) in enumerate(setups):
            rows = [("C", 0, None), ("N", -1, None), *extra]
            rng.shuffle(rows)
            out.append(_pack(30000 + 32 * (8 * i + j), age, rows))
    rng.shuffle(out)
    return tuple(out)
