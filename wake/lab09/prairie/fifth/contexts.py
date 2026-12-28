"""Group the frozen alignment table. No new combined starts."""
from collections import defaultdict, Counter
from replay import direct
import json


def group(stock, codes, pairs):
    after = [tuple(sorted(direct(p))) for p in stock]
    groups = defaultdict(Counter)
    count = 0
    for n, (i, j) in enumerate(pairs):
        for fixed, other in ((i, j), (j, i)):
            groups[fixed, after[other]][codes[2*n]] += 1
        count += 1
    assert 2*count == len(codes)
    multiple = [c for c in groups.values() if c.total() >= 2]
    mixed = [c for c in multiple if 0 < c['H'] < c.total()]
    return [len(groups), len(multiple), len(mixed), sum(c['0'] > 0 for c in mixed)]


def witness(stock):
    p, q, r = (set(stock[i]) for i in (16, 447, 93))
    assert direct(q) == direct(r)
    a, b = direct(p | q), direct(p | r)
    assert b - a == {(-1, 1)} and not a-b
    assert direct(a)-direct(b) == {(0, 1)}
    assert direct(b)-direct(a) == {(-2, 2)}
    for _ in range(11):
        a, b = direct(a), direct(b)
    assert a == {(0, -1), (0, 0), (0, 1)} and not b


if __name__ == '__main__':
    from align import pairs
    with open('aligned.json') as f:
        d = json.load(f)
    stock = [tuple(map(tuple, p)) for p in d['pool']]
    witness(stock)
    print(group(stock, d['codes'], pairs(stock)))
