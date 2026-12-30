"""Synthetic press heads. Decisions are collected before returning either result."""

from itertools import product
from typing import NamedTuple

from local import Keep


class Case(NamedTuple):
    period: int
    prior: int
    heat: int
    shift: int
    focus: int
    early: str


class Run(NamedTuple):
    # Actual rows (arrival, wait, send, done, known) by physical port.
    rows: tuple
    # Service durations supplied to the owner, with None for a hidden receipt.
    read: tuple


def cases(periods, prior, heat, calendars):
    for args in product(periods, prior, heat, (0, 1), (0, 1), calendars):
        yield Case(*args)


def dates(c):
    times = [[], []]
    for i, lead in enumerate((0, 0, c.prior, 0, 0, *map(int, c.early))):
        stamp = 8+c.period*i
        times[c.focus].append(stamp-lead)
        times[1-c.focus].append(stamp+(-4 if i == 0 else 0 if i < 5 else c.shift))
    return times


def heat_cost(sent, focus, residual):
    if sent[0] == sent[1]:
        return (9, 6) if not focus else (6, 9)
    return tuple(3 if 0 < sent[d]-sent[1-d] <= residual else 4 for d in (0, 1))


def run(c, policy, target=0, edit=""):
    """Run a real policy, or a scripted counterfactual for external scoring.

    target is one-based. The edited receipt never changes physical charges.
    """
    times = dates(c)
    people = None if isinstance(policy, str) else (policy(), policy())
    rows, receipts = ([], []), ([], [])
    clear = -1
    for i, due in enumerate(zip(*times, strict=True)):
        if min(due) <= clear:
            raise ValueError("previous pair not finished")
        if people:
            waits = tuple(p.arrival(due[d]-times[d][0]) for d, p in enumerate(people))
        elif policy in ("stop", "now"):
            waits = tuple(3 * int(policy == "stop" and d == c.focus and 2 <= i < 5)
                          for d in (0, 1))
        else:
            raise ValueError(policy)
        sends = tuple(t+w for t, w in zip(due, waits))
        cost = heat_cost(sends, c.focus, c.heat)
        done = tuple(t+k for t, k in zip(sends, cost))
        clear = max(done)
        if min(done) < max(due):
            raise ValueError("unexpected cross-frame dependency")
        observed = list(cost)
        if target and i+1 == target:
            if i < 5:
                raise ValueError("cannot edit the shared training prefix")
            if edit == "hide":
                observed[c.focus] = None
            elif edit == "swap":
                modified = list(sends)
                modified[1-c.focus] += 1-2*c.shift
                observed[c.focus] = heat_cost(modified, c.focus, c.heat)[c.focus]
            else:
                raise ValueError(edit)
        for d in (0, 1):
            rows[d].append((due[d], waits[d], sends[d], done[d], done[d]))
            receipts[d].append(observed[d])
            if people:
                people[d].receipt(observed[d])
    return Run(rows, receipts)


def first(predicate):
    return next((i for i, match in enumerate(predicate, 1) if match), 0)
