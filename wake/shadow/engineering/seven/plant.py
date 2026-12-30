"""Synthetic conveyor, individual platform and a downstream assembly step."""

from itertools import combinations
from typing import NamedTuple


class Scene(NamedTuple):
    width: int
    wire: int
    offset: int
    stride: int


class Run(NamedTuple):
    actions: int
    readings: str
    costs: tuple
    reasons: str
    edit: tuple


def wirings(width):
    # Each small truth table has a zero entry at input zero.
    result = {0}
    for size in (1, 2):
        for sub in combinations(range(width), size):
            for table in range(2, 1 << (1 << size), 2):
                wire = 0
                for x in range(1 << width):
                    key = sum(((x >> c) & 1) << j for j, c in enumerate(sub))
                    if (table >> key) & 1:
                        wire |= 1 << x
                result.add(wire)
    return sorted(result)


def scenes(width, wires):
    for wire in wires:
        for offset in range(1 << width):
            for stride in range(1, 1 << width, 2):
                yield Scene(width, wire, offset, stride)


def arrivals(case):
    n = 1 << case.width
    return (0, 0) + tuple((case.offset+i*case.stride) % n for i in range(2*n))


def charge(stopped, separate):
    if separate:
        a = 4
        b = 3 if stopped else 5
    else:
        a = b = 3 + 3*stopped
    return a, b, max(a, b)+2


def play(case, worker):
    # No access to the next input, the belt state or either other bill at choice.
    mask, bills, readings, reasons = 0, [], [], []
    for i, x in enumerate(arrivals(case)):
        action, reason = worker.arrive(x)
        stopped = (case.wire >> x) & 1
        bill = charge(stopped, action)
        mask |= action << i
        bills.append(bill)
        readings.append(str(bill[0]))
        reasons.append(reason)
        worker.complete(x, action, bill[0])
    return Run(mask, "".join(readings), tuple(bills), "".join(reasons), worker.edit)
