"""Generate the two-lane census. No command writes files."""
from itertools import product
from math import comb
import json


def route(groups, tail=0):
    """Hole positions, indexed locally. Position zero is the bay."""
    path = [0]
    last = 0
    for size in groups:
        path.extend(range(last + 1, last + size + 1))
        path.append(0)
        last += size
    path.extend(range(last + 1, last + tail + 1))
    return path


def machine(routes, word):
    """Compile a schedule into a table and run it using just empty slots."""
    index = [0] * len(routes)
    holes = [(i, 0) for i in range(len(routes))]
    table = {}
    for lane in word:
        index[lane] += 1
        src = (lane, routes[lane][index[lane]])
        assert tuple(holes) not in table
        table[tuple(holes)] = (src, holes[lane])
        holes[lane] = src
    assert tuple(holes) not in table
    assert index == [len(r) - 1 for r in routes]
    table[tuple(holes)] = None

    # Audit payloads with labels invisible to the decision function.
    cells = {(i, x) for i, r in enumerate(routes) for x in r}
    actual = {c: c for c in cells if c[1]}
    target = actual.copy()
    for i, r in enumerate(routes):
        for dest, src in zip(r, r[1:]):
            target[i, dest] = target.pop((i, src))
    for tick in range(len(table)):
        action = table[tuple(sorted(cells.difference(actual)))]
        if action is None:
            assert tick == len(word) and actual == target
            return table
        src, dest = action
        assert src in actual and dest not in actual and src[0] == word[tick]
        actual[dest] = actual.pop(src)
    raise AssertionError("did not stop")


def census(b, t, p):
    x, y = route(b), route(t, p)
    m, n = len(x) - 1, len(y) - 1
    stack = {(0, 0): 0}
    good = bad = 0
    yes = no = None

    def visit(i, j, prefix):
        nonlocal good, bad, yes, no
        if (i, j) == (m, n):
            good += 1
            if yes is None:
                yes = prefix
            return
        for a, c, step in ((i+1, j, "B"), (i, j+1, "T")):
            if a > m or c > n:
                continue
            key = x[a], y[c]
            if key in stack:
                bad += comb(m-a+n-c, m-a)
                if no is None:
                    no = [prefix + step + "B"*(m-a) + "T"*(n-c), stack[key], a+c]
            else:
                stack[key] = a+c
                visit(a, c, prefix + step)
                del stack[key]

    visit(0, 0, "")
    assert good + bad == comb(m+n, m)
    if yes is not None:
        machine([x, y], ["BT".index(c) for c in yes])
    return dict(B=b, T=t, p=p, total=good+bad, good=good, first=yes, collision=no,
                serial=no is None, moves=len(t) <= m and len(b) <= n,
                slots=len(t) <= sum(b) and len(b) <= sum(t)+p)


def two():
    for k in range(5):
        for b in range(k+1):
            for sizes in product((2, 3), repeat=k):
                for p in (1, 2, 3):
                    yield census(sizes[:b], sizes[b:], p)


def emit(rows):
    for row in rows:
        print(json.dumps(row, separators=(",", ":")))


if __name__ == "__main__":
    emit(two())
