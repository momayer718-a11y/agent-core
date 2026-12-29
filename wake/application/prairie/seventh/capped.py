"""Budgeted one-bit decisions. Use with stream.Planner.

Lamp choices are allowed only with an empty hand. A gate commits the T
pick when another shipment is due, with no separate ready observation.
"""
from bisect import bisect_right
from dataclasses import dataclass
from machine import compile_table


@dataclass(frozen=True)
class Choice:
    mode: str
    off: tuple | None
    on: tuple


def program(x, y, plans, mode='lamp'):
    """Collapse the light dimension. Keys are (hand, X, Y, T) only.

    A held lane is None. Ordinary rows contain a pick, a put or None
    (stop). A Choice is a single conditional operation for the host.
    """
    if mode not in ('lamp', 'gate'):
        raise ValueError("expected lamp or gate")
    versions = {}
    for key, move in compile_table(x, y, plans).items():
        versions.setdefault(key[:-1], {})[key[-1]] = move
    out = {}
    for view, branches in versions.items():
        if len(set(branches.values())) == 1:
            out[view] = next(iter(branches.values()))
            continue
        if view[0] != -1:
            raise ValueError("light needed while holding")
        off, on = branches[0], branches[1]
        if mode == 'gate' and (not on or on[:2] != ('pick', 2) or
                               (off is not None and off[:2] not in (('pick', 0), ('pick', 1)))):
            raise ValueError("a true gate must take T")
        out[view] = Choice(mode, off, on)
    return out


def _ordered(values, h, e, capacity):
    blocks = []
    i, n = 0, len(values)
    while i < n:
        left = values[i]
        hi = h[left] if i+1 < n and values[i+1] == left+1 else e[left]
        j = bisect_right(values, hi, i, min(n, i+capacity))
        blocks.append(values[i:j])
        i = j
    return blocks


def _partition(values, h, e, capacity):
    """Least number of lamp labels. A single deferred point is sufficient.

    After i items have been assigned, the next head is normally values[i].
    With carry=1 the prior block took values[i] and left values[i-1].
    In either case the rest starts at values[i+1].
    """
    n = len(values)
    cost = [[n+1, n+1] for _ in range(n)] + [[0, n+1]]
    chosen = [[None, None] for _ in range(n)]
    states = 1
    for i in range(n-1, -1, -1):
        for carry in (0, 1):
            if carry and (i < 2 or values[i] != values[i-1]+1):
                continue
            states += 1
            head = values[i-carry]
            regular, extended = h[head], e[head]
            for j in range(min(n, i+capacity), i, -1):
                last = values[j-1] if j > i+1 else head
                if last <= regular or (last <= extended and values[i+1] != head+1):
                    if 1+cost[j][0] < cost[i][carry]:
                        cost[i][carry] = 1+cost[j][0]
                        chosen[i][carry] = j, 0
                if j == i+1 or j == n or values[j] != values[j-1]+1:
                    continue
                second = values[j] if j == i+2 else values[i+1]
                if values[j] <= regular or (values[j] <= extended and second != head+1):
                    if 1+cost[j][1] < cost[i][carry]:
                        cost[i][carry] = 1+cost[j][1]
                        chosen[i][carry] = j, 1
    blocks = []
    i = carry = 0
    while i < n:
        j, skip = chosen[i][carry]
        block = (values[i-carry],) + values[i+1:j-skip]
        if skip:
            block += (values[j],)
        blocks.append(block)
        i, carry = j, skip
    return blocks, states


def partition(planner, totals, checks, mode='lamp'):
    """Optimal blocks for a bound on conditional choices per successful run."""
    if type(checks) is not int or checks < 0:
        raise ValueError("nonnegative integer check budget required")
    values = planner._validate(totals)
    if mode == 'gate':
        return _ordered(values, planner.H, planner.H, checks+1)
    if mode == 'lamp':
        return _partition(values, planner.H, planner.E, checks+1)[0]
    raise ValueError("expected lamp or gate")


def catalog(planner, totals, checks, mode='lamp'):
    """Select one block at admission and install only its operation table."""
    return [(block, program(planner.x, planner.y, planner.plans(block), mode))
            for block in partition(planner, totals, checks, mode)]


def minimum_checks(planner, totals, labels, mode='lamp'):
    """Inverse tradeoff. A larger check budget cannot invalidate a solution."""
    if type(labels) is not int or labels < 1:
        raise ValueError("positive integer label budget required")
    values = planner._validate(totals)
    low, high = 0, len(values)-1
    if len(partition(planner, values, high, mode)) > labels:
        raise ValueError("too few labels even with unlimited conditional choices")
    while low < high:
        mid = (low+high)//2
        if len(partition(planner, values, mid, mode)) <= labels:
            high = mid
        else:
            low = mid+1
    return low
