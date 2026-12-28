"""Post-B experiment. Enumerate all tied and strict compromise actions separately."""
from collections import Counter
from itertools import product
from pathlib import Path
import json


def winners(row):
    v = min(row)
    return {i for i, x in enumerate(row) if x == v}


def run(bound, n, d):
    totals, first = Counter(), {}
    rows = list(product(range(bound+1), repeat=3))
    best = {r: winners(r) for r in rows}
    for x, y in product(rows, repeat=2):
        allowed = best[x] | best[y]
        if len(allowed) == 3:
            continue
        left = winners([a*n + b*(d-n) for a, b in zip(x, y)])
        right = winners([a*(d-n) + b*n for a, b in zip(x, y)])
        def add(event):
            totals[event] += 1
            first.setdefault(event, [list(x), list(y), sorted(left), sorted(right)])
        if (left | right) - allowed:
            add('possible')
            if any(len(w) > 1 and w - allowed for w in (left, right)):
                add('tied')
            if any(len(w) == 1 and w - allowed for w in (left, right)):
                add('strict')
            if len(left) == len(right) == 1:
                if left == right:
                    add('strict_constant')
                else:
                    add('strict_change')
    counts = {k: totals[k] for k in ('possible', 'tied', 'strict', 'strict_constant', 'strict_change')}
    return dict(bound=bound, correct=n, out_of=d, tables=len(rows)**2, counts=counts, first=first)


def calculate():
    return [run(m, n, d) for m in (3, 4, 5) for n, d in [(1, 2), (3, 5), (2, 3), (3, 4), (4, 5)]]


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('checks require normal Python')
    data = calculate()
    assert data == json.loads(Path(__file__).with_suffix('.json').read_text(encoding='utf-8'))
    for r in data:
        print(r['bound'], r['correct'], r['out_of'], r['counts'])
