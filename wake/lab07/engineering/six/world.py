"""Paired private work streams. No scheduler state enters an observer."""

from functools import lru_cache
from itertools import product
from typing import NamedTuple

from observer import habit
from sightline import frame


def check(ok, what):
    if not ok:
        raise AssertionError(what)


class Scene(NamedTuple):
    n: int
    period: int
    wait: int
    penalty: int
    prep: int
    event: int
    lag: int
    plant: str
    shift: int
    early: int
    side: int

    def arrival(self, seat, i):
        nominal = self.period * (i + 1)
        if seat == self.side:
            return nominal - (self.early if i == self.event else 0)
        return nominal + (self.shift if i >= 4 else 0)

    def promise(self):
        return self.wait + self.prep + 2


def development():
    for plant, shift, early, side in product(("heat", "plain"), (0, 1, -3, 4), range(5), (0, 1)):
        yield Scene(12, 24, 3, 5, 2, 6, 0, plant, shift, early, side)


def projected(past, at):
    return tuple(map(tuple, frame(past, at)))


def view_at(rows, seat, i):
    return projected(rows[seat][:i], rows[seat][i][0])


def batch(scene, i, arrivals, waits):
    submissions = [a + h for a, h in zip(arrivals, waits)]
    pair = []
    for s in (0, 1):
        delta = submissions[s] - submissions[1-s]
        natural = s == scene.side and i == scene.event
        duration = scene.prep + 2
        if i == 1 and s == scene.side:
            duration += 1
        if delta == 0:
            duration += scene.penalty
        elif scene.plant == "heat" and delta == 1:
            duration -= 1
        if scene.plant == "light" and natural and scene.early:
            duration -= 1
        end = submissions[s] + duration
        known = end + (scene.lag if natural else 0)
        check(duration >= 2, "missing service")
        pair.append([arrivals[s], waits[s], submissions[s], end, known])
    return pair


def play(scene, observer=habit, *, edit=None, force=None):
    """Apply both local decisions first. Optional changes are evaluator controls."""
    past = ([], [])
    for i in range(scene.n):
        arrivals = [scene.arrival(s, i) for s in (0, 1)]
        if i:
            check(max(r[-1][3] for r in past) <= min(arrivals), "overlapping batches")
        waits = []
        for s in (0, 1):
            view = projected(past[s], arrivals[s])
            if edit is not None:
                view = edit(s, i, view)
            action = observer(scene.wait, view)
            if force is not None:
                action = force(s, i, action)
            check(type(action) is int and action in (0, scene.wait), "unknown action")
            waits.append(action)
        for stream, row in zip(past, batch(scene, i, arrivals, waits)):
            stream.append(row)
    check(all(len(stream) == scene.n for stream in past), "missing tail")
    return past


def encoded(rows):
    return [sum(int(r[1] > 0) << i for i, r in enumerate(stream)) for stream in rows]


def expand(scene, masks):
    """Expand the recorded waits into full timing rows without querying a policy."""
    result = ([], [])
    for i in range(scene.n):
        arrivals = [scene.arrival(s, i) for s in (0, 1)]
        waits = [scene.wait * ((m >> i) & 1) for m in masks]
        for stream, row in zip(result, batch(scene, i, arrivals, waits)):
            stream.append(row)
    return result


@lru_cache(maxsize=2048)
def kept(scene):
    return play(scene)


def force_stop(scene):
    def directive(s, i, proposed):
        return 0 if s == scene.side and i > scene.event else proposed

    return play(scene, force=directive)


def formation_check(scene, rows):
    s = scene.side
    check(all(r[1] == scene.wait * int(k == s and i >= 2)
              for k, stream in enumerate(rows) for i, r in enumerate(stream)), "formation")
    mask = encoded(rows)
    mask[s] ^= 1 << 3
    alt = expand(scene, mask)
    extra = [alt[k][3][3] - rows[k][3][3] for k in (s, 1-s)]
    check(extra == [scene.penalty - scene.wait, scene.penalty] and min(extra) > 0, "old benefit")
    return extra
