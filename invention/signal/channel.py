"""Host-side expression admission, a separate label calculation and error floors."""

from collections import defaultdict
from itertools import combinations, product

from ..field.environment import valid
from .plan import BITS


def permitted(ticket, flags):
    return (
        valid(ticket)
        and type(flags) is tuple
        and len(flags) == len(ticket[1])
        and all(
            (
                type(meta) is tuple
                and len(meta) == 5
                and all(type(x) is bool for x in meta)
            )
            if k == "A"
            else meta is None
            for (k, _), meta in zip(ticket[1], flags, strict=True)
        )
    )


def compile_feature(expr):
    count = 0

    def visit(node, depth):
        nonlocal count
        count += 1
        if depth > 64 or count > 512:
            raise ValueError("expression quota")
        if type(node) is bool:
            return lambda x: node
        if type(node) is int and 0 <= node < 5:
            return lambda x: x[node]
        if type(node) is tuple and node and type(node[0]) is str:
            op = node[0]
            if op == "not" and len(node) == 2:
                child = visit(node[1], depth + 1)
                return lambda x: not child(x)
            if op in ("and", "or") and len(node) == 3:
                a, b = visit(node[1], depth + 1), visit(node[2], depth + 1)
                if op == "and":
                    return lambda x: a(x) and b(x)
                return lambda x: a(x) or b(x)
        raise ValueError("bad selector")

    return visit(expr, 1) if expr is not None else lambda x: None


def read(values, fn):
    return tuple(fn(x) if x is not None else None for x in values)


def label(ticket, flags, law):
    # Independent implementation for grading; the desk uses plan.referee.
    now, events = ticket
    end = min(t for k, t in events if k == "C") + 10
    if now <= end or any(k == "H" and t <= end for k, t in events):
        return False
    timely = [
        x for (_, t), x in zip(events, flags, strict=True) if x is not None and t <= end
    ]
    for a, b, c, d, e in timely:
        plain = (a and not b) or (a and c)
        if (
            (law in ("stamp", "pair") and e)
            or (law == "payload" and plain)
            or (law == "switch" and ((d and e) or (not d and plain)))
        ):
            return False
    return not (
        law == "pair" and any(a[2:4] != b[2:4] for a, b in combinations(timely, 2))
    )


def forced_errors(rows, labels, feature):
    # Optimal decision given the encoded input, even with all test labels.
    groups = defaultdict(lambda: [0, 0])
    for (ticket, flags), v in zip(rows, labels, strict=True):
        groups[ticket, read(flags, feature)][v] += 1
    return sum(min(g) for g in groups.values())


def necessary_states(pair_response):
    # Two messages with different rows or columns in the response matrix
    # can never be interchangeable in a stateless per-message encoding.
    fingerprints = set()
    for x in BITS:
        fingerprints.add(
            tuple((pair_response(x, y), pair_response(y, x)) for y in BITS)
        )
    return len(fingerprints)


def witness_floor():
    # Even the best 1-bit encoder on the unsigned four-code square fails.
    def floor(bits):
        groups = defaultdict(lambda: [0, 0])
        for i, j in product(range(4), repeat=2):
            groups[bits[i], bits[j]][i == j] += 1
        return sum(min(g) for g in groups.values())

    return min(map(floor, product((0, 1), repeat=4)))
