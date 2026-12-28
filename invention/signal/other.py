"""Additional unseen schedules for falsification of the preflight heuristic."""

from random import Random

from .later import desk, independent, unseen
from .plan import BITS, archive, build, fresh

OTHER = ("last", "third", "ends")


def bank():
    rng = Random(4977751)
    rows = []
    for i in range(1500):
        n = 1 + i % 5
        flags = tuple(rng.choice(BITS) for _ in range(n))
        delays = sorted(rng.sample(range(11), n))
        for values in (flags, flags[::-1]):
            rows.append(
                build(943, 19, 12, tuple(zip(delays, values, strict=True)), i % 4 == 0)
            )
    result = tuple(dict.fromkeys(rows))
    if set(result) & (set(unseen() + fresh()) | {(t, f) for t, f, _ in archive()}):
        raise AssertionError("new cases overlap")
    return result


def answer(ticket, flags, law):
    if law not in OTHER:
        return desk(ticket, flags, law)
    now, events = ticket
    end = min(t for k, t in events if k == "C") + 10
    if now <= end or any(k == "H" and t <= end for k, t in events):
        return False
    values = sorted(
        (t, x[-1])
        for (k, t), x in zip(events, flags, strict=True)
        if k == "A" and t <= end
    )
    if not values:
        return True
    if law == "third":
        return not (values[2][1] if len(values) > 2 else any(b for _, b in values))
    return not values[-1][1] or (law == "ends" and not values[0][1])


def truth(ticket, flags, law):
    if law not in OTHER:
        return independent(ticket, flags, law)
    now, events = ticket
    anchor = min(t for k, t in events if k == "C")
    if now - anchor < 11 or any(t - anchor < 11 and k == "H" for k, t in events):
        return False
    rows = [
        (t, x[4], i)
        for i, ((k, t), x) in enumerate(zip(events, flags, strict=True))
        if k == "A" and t - anchor < 11
    ]
    stamps = {sum(item > other for other in rows) + 1 for item in rows if item[1]}
    if law == "third":
        return 3 not in stamps if len(rows) >= 3 else not stamps
    return len(rows) not in stamps or (law == "ends" and 1 not in stamps)
