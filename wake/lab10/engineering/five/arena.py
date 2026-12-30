"""A tick-based host. Decisions precede all admissions on the same tick."""

from collections import deque
from dataclasses import dataclass
from itertools import combinations, product


@dataclass(frozen=True)
class Scene:
    key: str
    gate: str
    phase: int
    arrivals: tuple


@dataclass(frozen=True)
class Trace:
    waits: tuple
    starts: tuple
    collisions: tuple
    blocked: tuple
    edit: tuple = ()


def scenes(label, period, count):
    waves = []
    for slots in combinations(range(period), count):
        if min(y - x for x, y in zip(slots, slots[1:] + (slots[0] + period,))) >= 2:
            waves.append(tuple(at + period * i for i in range(5) for at in slots))
    settings = product(("rigid", "spring", "memory"), (0, 1), waves, waves)
    for k, (gate, phase, a, b) in enumerate(settings):
        yield Scene(f"{label}{k:04d}", gate, phase, (a, b))


def replace_segment(dates, seen, actions):
    """At the first wait, replace only the visible suffix starting at the first match."""
    gap = dates[-1] - dates[-2]
    lo = next(i for i in range(1, len(seen)) if dates[i] - dates[i - 1] == gap)
    if any(actions):
        raise ValueError("not the first change")
    for i in range(lo, len(seen)):
        seen[i] = dates[i] + 1
    return lo, len(seen)


def run(scene, choose=None, *, edit=None, script=None):
    """Supply a local policy, or an externally fixed replay schedule, never both."""
    if (choose is None) == (script is None) or (edit is not None and script is not None):
        raise ValueError("inconsistent intervention")
    dates = scene.arrivals
    seen, waits, starts = ([], []), ([], []), ([], [])
    waiting = deque()
    deferred = []
    active = None
    collisions, blocked = [], []
    t, reopen, completed = 0, 0, 0
    changes = ()
    n = sum(map(len, dates))
    while completed < n:
        if active is not None:
            seen[active].append(t)
            completed += 1
            active = None
        if completed == n:
            break
        if t > max(s[-1] for s in dates) + 1 + 2 * n:
            raise ArithmeticError("drain bound exceeded")

        decisions = []
        for side in (0, 1):
            j = len(waits[side])
            if j >= len(dates[side]) or dates[side][j] != t:
                continue
            if script is not None:
                move = script[side][j]
            else:
                local = dates[side][:j+1]
                history = tuple(waits[side])
                if edit == (side, j):
                    changes = (side, j, *replace_segment(local, seen[side], history))
                move = choose(local, tuple(seen[side]), history)
            if type(move) is not int or move not in (0, 1) or (not j and move):
                raise ValueError("illegal act")
            decisions.append((side, move))

        enter, deferred = deferred, []
        for side, move in decisions:
            waits[side].append(move)
            (deferred if move else enter).append(side)
        if len(enter) == 2:
            if enter[0] == enter[1]:
                raise ValueError("overtaking")
            first = (t + scene.phase) % 2
            enter = [first, 1 - first]
            if scene.gate != "rigid":
                extra = (scene.gate == "memory" and collisions and t - collisions[-1] <= 5)
                reopen = max(reopen, t + (2 if extra else 1))
            collisions.append(t)
        waiting.extend(enter)
        if t < reopen:
            blocked.append(t)
        elif waiting:
            active = waiting.popleft()
            starts[active].append(t)
        t += 1

    if (edit is not None) != bool(changes) or deferred or active is not None or waiting:
        raise ArithmeticError("unfinished intervention or work")
    return Trace(tuple(map(tuple, waits)), tuple(map(tuple, starts)),
                 tuple(collisions), tuple(blocked), changes)


def first_waits(scene, trace):
    changes = [(at, p, j) for p in (0, 1) for j, at in enumerate(scene.arrivals[p])
               if trace.waits[p][j]]
    return [x for x in changes if x[0] == min(changes)[0]]


def single(scene, owner, index):
    picks = tuple(tuple(int((p, j) == (owner, index)) for j in range(len(dates)))
                  for p, dates in enumerate(scene.arrivals))
    return run(scene, script=picks)


def view(scene, trace, p, j):
    """Reconstruct the actual local inputs, including a persistent memory edit."""
    dates = scene.arrivals[p][:j+1]
    seen = [s+1 for s in trace.starts[p][:j] if s < dates[-1]]
    if trace.edit:
        q, when, lo, hi = trace.edit
        if p == q and j >= when:
            seen[lo:hi] = [d+1 for d in dates[lo:hi]]
    return dates, tuple(seen), trace.waits[p][:j]
