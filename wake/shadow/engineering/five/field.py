"""Two independent calendars and a start-up mechanism, in integer ticks."""

from itertools import product
from typing import NamedTuple

PLANTS = ("power", "port0", "port1")


def calendars(period):
    return tuple(map("".join, product("01", repeat=period)))


def arrivals(calendar):
    return tuple(12*i + int(x) for i, x in enumerate(calendar * 6))


class Run(NamedTuple):
    actions: tuple
    elapsed: tuple


def starts(plant, sent):
    if sent[0] != sent[1]:
        return sent
    if plant == "power":
        return sent[0]+3, sent[1]+3
    if plant == "port0":
        return sent[0], sent[1]+1
    if plant == "port1":
        return sent[0]+1, sent[1]
    raise ValueError(plant)


def run(plant, times, make=None, fixed=None, transplant=None):
    """All arrivals are fixed. A transplant replaces only one local past.

    A transplant is (owner, zero-based decision index, donor run). Donor
    actions up to that point must agree with the recipient's past actions.
    """
    if (make is None) == (fixed is None):
        raise ValueError("provide one policy")
    actors = [make(), make()] if make is not None else None
    actions, elapsed = [[], []], [[], []]
    clear = [-1, -1]
    for i, here in enumerate(zip(*times, strict=True)):
        if min(here) <= max(clear):
            raise ValueError("overlapping work")
        if transplant is not None and i == transplant[1]:
            side, _, other = transplant
            new = make()
            for j in range(i):
                local = times[side][j] - times[side][0]
                if new.arrival(local) != actions[side][j] or other.actions[side][j] != actions[side][j]:
                    raise ValueError("inconsistent replacement")
                new.returned(local + other.elapsed[side][j])
            actors[side] = new
        # Both choices are made before either completion or evaluation.
        a = tuple(actors[d].arrival(here[d] - times[d][0]) if actors is not None
                  else fixed[d][i] for d in (0, 1))
        if min(a) < 0 or max(a) > 1 or (i < 2 and any(a)):
            raise ValueError("invalid action")
        sent = tuple(h+w for h, w in zip(here, a))
        start = starts(plant, sent)
        clear = [k+2 for k in start]
        if min(clear) <= max(here):
            raise ValueError("completion before last decision")
        for d in (0, 1):
            actions[d].append(a[d])
            elapsed[d].append(clear[d] - here[d])
            if actors is not None:
                actors[d].returned(clear[d] - times[d][0])
    return Run(tuple(map(tuple, actions)), tuple(map(tuple, elapsed)))


def constant_plan(n, bit):
    return ((0, 0) + (bit,) * (n-2),) * 2


def shift(actual):
    return tuple(action[:2] + action[-1:] + action[2:-1] for action in actual.actions)
