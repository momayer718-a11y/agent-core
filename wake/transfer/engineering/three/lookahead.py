"""Shortest distinguishing request word for a closed deterministic table."""

import re

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


def _name(value):
    if type(value) is not str or not _ID.fullmatch(value):
        raise ValueError("invalid identifier")


def _validate(model, states):
    if type(model) is not dict or not model:
        raise ValueError("expected a nonempty model")
    alphabet = None
    for state, row in model.items():
        _name(state)
        if type(row) is not dict or not row:
            raise ValueError("expected a nonempty request table")
        if alphabet is None:
            alphabet = row.keys()
        elif row.keys() != alphabet:
            raise ValueError("inconsistent request sets")
        for request, edge in row.items():
            _name(request)
            if type(edge) is not list or len(edge) != 2:
                raise ValueError("expected [reply, next_state]")
            reply, target = edge
            _name(reply)
            _name(target)
            if target not in model:
                raise ValueError("transition to unknown state")
    if type(states) is not list or not states:
        raise ValueError("expected a nonempty state list")
    seen = set()
    for state in states:
        _name(state)
        if state not in model or state in seen:
            raise ValueError("unknown or repeated state")
        seen.add(state)
    return sorted(alphabet)


def diverge(model: dict, states: list[str]) -> list[str] | None:
    """Return the shortest, then lexicographically first word splitting any two.

    Both inputs are read-only. A singleton or a set of behaviorally equivalent
    states returns None. The result is a possible distinction, not a schedule.
    """
    alphabet = _validate(model, states)
    if len(states) == 1:
        return None

    parent = {s: s for s in model}
    size = dict.fromkeys(model, 1)

    def root(x):
        while x != parent[x]:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def connect(a, b):
        x, y = root(a), root(b)
        if x == y:
            return False
        if size[x] < size[y]:
            x, y = y, x
        parent[y] = x
        size[x] += size[y]
        return True

    # One prefix per group. Process letters before pairs so a second pair
    # cannot hide a lexicographically smaller witness for that prefix.
    first = states[0]
    initial = [(first, s) for s in states[1:]]
    for a, b in initial:
        connect(a, b)
    groups = [(-1, "", initial)]
    index = 0
    while index < len(groups):
        pairs = groups[index][2]
        for q in alphabet:
            fresh = []
            for a, b in pairs:
                u, x = model[a][q]
                v, y = model[b][q]
                if u != v:
                    word = [q]
                    cursor = index
                    while cursor:
                        cursor, letter, _ = groups[cursor]
                        word.append(letter)
                    word.reverse()
                    return word
                # An already connected pair has a path of earlier pairs.
                # Any suffix distinguishing its ends must split a path edge.
                if connect(x, y):
                    fresh.append((x, y))
            if fresh:
                groups.append((index, q, fresh))
        index += 1
    return None
