"""Enumerate the asymmetric preregistration, retaining counterexamples."""
from itertools import product
import json
from cuts import Cuts
from machine import compile_table, replay


def cases():
    for q in range(2, 8):
        for k in range(1, q):
            for seq in product((2, 3), repeat=q):
                yield 'grid', seq[:k], seq[k:]
    for y in ((2,), (3,), (2, 2), (2, 3), (3, 2), (2, 5, 2)):
        for r in range(1, sum(y)+len(y)+4):
            k = sum(y)+r
            yield 'edge', (2,)*k, y
            yield 'edge', tuple((5, 2)[i % 2] for i in range(k)), y


def high_load(x, y):
    """Preregistered prediction. None when the lower endpoint is not predicted."""
    if len(x)-sum(y) < len(y)-sum(x):
        x, y = y, x
    m, n = len(x)+sum(x), len(y)+sum(y)
    r = len(x)-sum(y)
    if r < 2:
        return None
    if r > n+2:
        return []
    return list(range(m-n-1, m+n+4-2*r))


def run():
    states = half = 0
    seen = set()
    for batch, x, y in cases():
        solve = Cuts(x, y, 50_000_000-states)
        states += solve.states
        m, n = len(x)+sum(x), len(y)+sum(y)
        values = solve.feasible
        row = dict(batch=batch, x=x, y=y, repeat=(x,y) in seen,
                   states=solve.states, R=solve.radius, **solve.right)
        seen.add((x, y))
        naive = set(range(max(1, abs(m-n)-1), m+n+2-max(1, len(x)-sum(y), len(y)-sum(x))))
        row['false_allow'] = sorted(naive.difference(values))
        row['false_deny'] = sorted(set(values).difference(naive))
        predicted = high_load(x, y)
        if predicted is None:
            row['offline_error'] = not values or values != list(range(values[0], m+n+1))
        else:
            row['offline_error'] = values != predicted
        row['radius_error'] = []
        row['lamp_error'] = []
        row['families'] = []
        used = 0

        def save(name, plans):
            nonlocal used
            table = compile_table(x, y, plans)
            for p, w in plans.items():
                assert replay(x, y, m+n+1, p, table) == w
                used += 2*len(w)
            row['families'].append([name, [[p, w] for p, w in plans.items()]])

        if values:
            lo, hi = values[0], values[-1]
            save('first', solve.plans(lo))
            save('last', solve.plans(hi))
        for left in values:
            h, i, e, gap, nxt = [row[t][left] for t in 'HIEGN']
            if h != min(values[-1], left+row['R']):
                row['radius_error'].append(left)
            endmask = ((1 << (e-left+1))-1) << left
            if not (i == h <= e <= h+1 and solve.ends[left] == endmask and
                    (e == h or (gap == e and nxt < e))):
                row['lamp_error'].append(left)
            if e > h:
                save('pair', solve.plans(left, 'E'))
                save('skip', solve.plans(left, 'G'))
        half += used
        row['half'] = used
        assert half <= 20_000_000
        print(json.dumps(row, separators=(',', ':')), flush=True)


if __name__ == '__main__':
    run()
