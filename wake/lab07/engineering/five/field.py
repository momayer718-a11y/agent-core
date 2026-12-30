"""Two local arrival streams. Only the field sees both actions or the physical law."""

from itertools import product
from typing import NamedTuple

from slots import occupancy


class Scene(NamedTuple):
    n: int
    a: int
    b: int
    cost: int
    side: int = -1
    at: int = -1

    def arrival(self, s, i):
        return 12 * i + 3 * (((self.a, self.b)[s] >> (i % 4)) & 1)

    def shock(self, s, i):
        return int(self.side == s and self.at == i)


def development():
    for cost, limit in product((2, 3, 4), (5, 6, 7, 8)):
        for side, at in [(-1, -1), *product(range(2), range(4))]:
            yield Scene(20, 0, 0, cost, side, at), limit


def check(ok, reason):
    if not ok:
        raise AssertionError(reason)


def visible(past, edit, s, i, scene):
    if edit == "erase":
        return ()
    if edit == "lag":
        previous = 0
        history = []
        for a, h, f in past:
            history.append((a, h, a + h + 2 + previous))
            previous = f - a - h - 2
        return tuple(history)
    if edit == "chip" and s == scene.side and i > scene.at:
        return tuple((a, h, f - int(j == scene.at)) for j, (a, h, f) in enumerate(past))
    if isinstance(edit, tuple):
        side, cut = edit
        if s == side and i >= cut:
            return tuple((a, h, a + h + 2 if j < cut else f)
                         for j, (a, h, f) in enumerate(past))
    return tuple(past)


def run(scene, world, decide, edit=None):
    """All rows are (original arrival, submitted, start, finish)."""
    check(world in ("press", "meter"), "unknown world")
    past = ([], [])
    rows = ([], [])
    for i in range(scene.n):
        arrival = [scene.arrival(s, i) for s in range(2)]
        submissions = []
        for s in range(2):
            now = arrival[s]
            check(not past[s] or past[s][-1][2] <= now, "unreturned job")
            local = visible(past[s], edit, s, i, scene)
            hold = decide(now, local)
            check(type(hold) is int and hold in (0, 1) and (i > 0 or hold == 0), "action")
            submissions.append(now + hold)
        triggers = submissions if world == "press" else arrival
        cost = scene.cost if triggers[0] == triggers[1] else 0
        for s in range(2):
            a, sub = arrival[s], submissions[s]
            start = sub + cost + scene.shock(s, i)
            finish = start + 2
            past[s].append((a, sub - a, finish))
            rows[s].append((a, sub, start, finish))
    times = {name(s, i): list(row[1:]) for s in range(2) for i, row in enumerate(rows[s])}
    evidence = occupancy(times, 2)
    check(len(times) == 2 * scene.n and evidence["area"] == 4 * scene.n
          and evidence["over"] == 0 and evidence["peak"] <= 2, "service or capacity")
    return rows


def name(s, i):
    return "AB"[s] + f"{i:02d}"


def receipts(rows, s, cut):
    return tuple((a, t - a, f) for a, t, b, f in rows[s][:cut])


def masks(rows):
    return [sum((t - a) << i for i, (a, t, b, f) in enumerate(side)) for side in rows]


def decode(scene, world, actions):
    """Expand two integer masks into complete rows, for reading the records."""
    rows = ([], [])
    for i in range(scene.n):
        a = [scene.arrival(s, i) for s in range(2)]
        sub = [a[s] + ((actions[s] >> i) & 1) for s in range(2)]
        collide = sub[0] == sub[1] if world == "press" else a[0] == a[1]
        for s in range(2):
            start = sub[s] + scene.cost * collide + scene.shock(s, i)
            rows[s].append((a[s], sub[s], start, start + 2))
    return rows
