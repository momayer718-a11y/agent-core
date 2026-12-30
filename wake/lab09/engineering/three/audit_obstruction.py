"""Construct every irreducible counterexample directly from the five laws."""

from collections import Counter
from csv import DictReader
from itertools import product
from pathlib import Path


def pattern(n, points, edges):
    return ("".join(str(points.get(i, "?")) for i in range(n)),
            "".join(str(edges.get(i, "?")) for i in range(n-1)))


def symbolic(f, n):
    value = lambda a, b: (f >> (a+a+b)) & 1
    answers = Counter(value(a, b) for a, b in product((0, 1), repeat=2))
    if len(answers) == 1:
        for i in range(n-1):
            yield pattern(n, {}, {i: 1-value(0, 0)})
        return
    if min(answers.values()) == 2:
        left_used = value(0, 0) != value(1, 0)
        right_used = value(0, 0) != value(0, 1)
        if not (left_used and right_used):
            for i in range(n-1):
                for bit in (0, 1):
                    yield pattern(n, {i+int(right_used): bit}, {i: 1-value(bit, bit)})
            return
        # A connected path of given edges and two inconsistent pinned ends.
        for low in range(n-1):
            for high in range(low+1, n):
                for word in product((0, 1), repeat=high-low+1):
                    edges = {low+i: value(a, b) for i, (a, b) in enumerate(zip(word, word[1:]))}
                    yield pattern(n, {low: word[0], high: 1-word[-1]}, edges)
        return

    s = min(answers, key=answers.get)
    (a, b), = ((x, y) for x, y in product((0, 1), repeat=2) if value(x, y) == s)
    for i in range(n-1):
        # A special edge with a conflicting pinned endpoint.
        yield pattern(n, {i: 1-a}, {i: s})
        yield pattern(n, {i+1: 1-b}, {i: s})
    if a == b:
        # An ordinary edge whose two endpoint values are both forced.
        for i in range(n-1):
            for outer_left in range(1+int(i > 0)):
                for outer_right in range(1+int(i < n-2)):
                    x = {}
                    y = {i: 1-s}
                    if outer_left:
                        y[i-1] = s
                    else:
                        x[i] = a
                    if outer_right:
                        y[i+1] = s
                    else:
                        x[i+1] = b
                    yield pattern(n, x, y)
    else:
        for i in range(n-2):
            yield pattern(n, {}, {i: s, i+1: s})
        for i in range(n-1):
            for j in range(i+1, n):
                yield pattern(n, {i: a, j: b}, {k: 1-s for k in range(i, j)})


def times(xs, ys):
    n = len(xs)
    t = [(3*i+2, False, i) for i, ch in enumerate(xs, 1) if ch != "?"]
    t += [(3*i+2, True, i) for i, ch in enumerate(ys, 3) if ch != "?"]
    return (max(a for a, _, _ in t), max(a+int(y) for a, y, _ in t),
            6*n+10-min(a for a, _, _ in t),
            max(a+(5*(i % 2) if y else (i+i) % 9) for a, y, i in t))


def possible(f, n):
    all_views = set()
    for xs in product((0, 1), repeat=n):
        ys = tuple((f >> (2*a+b)) & 1 for a, b in zip(xs, xs[1:]))
        # Base-three expansion with a missing field encoded by digit zero.
        words = [0]
        for v in xs+ys:
            words = [x*3+j for x in words for j in (0, v+1)]
        all_views.update(words)
    return len(all_views)


def run():
    def read(name):
        with Path(name).open(encoding="utf-8", newline="") as f:
            return list(DictReader(f))
    laws = read("widths.csv")
    samples = read("witnesses.csv")
    assert {(int(r["f"]), int(r["n"])) for r in laws} == set(product(range(16), range(2, 6)))
    result = set()
    for item in laws:
        f, n = int(item["f"]), int(item["n"])
        distribution = Counter()
        for xs, ys in symbolic(f, n):
            width = len((xs+ys).replace("?", ""))
            distribution[width] += 1
            result.add(tuple(map(str, (f, n, xs, ys, width, *times(xs, ys)))))
        assert possible(f, n) == int(item["compatible"])
        assert sum(distribution.values()) == int(item["minimal"])
        assert max(distribution) == int(item["largest"])
        assert all(distribution[k] == int(item[f"size{k}"]) for k in range(1, 7))
    assert len(result) == len(samples) and result == {tuple(row.values()) for row in samples}
    return len(laws), len(samples)


if __name__ == "__main__":
    print(run())
