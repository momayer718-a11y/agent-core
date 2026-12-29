"""Independent labelled-cell audit of the first census."""
from collections import Counter
from csv import DictReader
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def records(filename):
    with (ROOT / filename).open('r', encoding='utf-8', newline='') as stream:
        yield from DictReader(stream)


def cells(x, size):
    return tuple(i for i in range(size) if (x >> i) & 1)


def mask(positions):
    return sum(1 << i for i in positions)


def rotate(v, size, red=False):
    return tuple(sorted((i + 1) % size if (i + 1) % size not in v
                        and (i != 0 or not red) else i for i in v))


@lru_cache(maxsize=2048)
def ab(a, b, in_place):
    request = 0 in a and 1 not in a
    act = int(request and b == 0 and in_place and all(i in a for i in (8, 9, 10)))
    red = b == 1 or (not act and b == 0)
    return (rotate(a, 14, red), (b + 1 - act) % 6, act,
            int(request and not red), int(not act and b == 0))


@lru_cache(maxsize=65536)
def rollers(c, m, swept):
    request = 0 in c and 1 not in c
    return rotate(c, m, swept), int(request and not swept), int(request and swept)


def check_route(initial, m, tag, end):
    a, b, c = tuple(range(0, 14, 2)), 0, cells(initial, m)
    skip = tag.startswith('S')
    last = -1 if tag == 'free' else 10 if tag.endswith('c') else end
    seen = {}
    used = na = nb = nc = stops = 0
    drop = -1
    for t in range(end + 1):
        if drop < 0 and t >= 7 and 2 not in c and 3 not in c and 4 not in c:
            drop = t
        if t >= 11:
            state = a, b, c, drop < 0
            if state in seen:
                s, u, x, y, z, w = seen[state]
                return (drop, s, t-s, used-u, na-x, nb-y, nc-z, stops-w)
            seen[state] = t, used, na, nb, nc, stops
        c, pc, stop = rollers(c, m, b == 3 and t <= last)
        a, b, act, pa, pb = ab(a, b, drop < 0 and not (skip and t == 6))
        used += act
        na += pa
        nb += pb
        nc += pc
        stops += stop
    raise AssertionError((m, initial, tag, 'no repetition by declared end'))


def audit_first():
    orbits = {r['id']: tuple(int(r[k]) for k in 'pre period use a b c waits'.split())
              for r in records('orbits.csv')}
    counts = Counter()
    rows = iter(records('pairs.csv'))
    for m in range(6, 21):
        for x in range(1, 1 << m):
            if x & (x << 1) or (x & 1 and x >> (m - 1)):
                continue
            r = next(rows)
            assert (int(r['m']), int(r['mask'])) == (m, x)
            clean = (m - 3) not in cells(x, m)
            assert int(r['hit3']) == int(not clean)
            for tag, field in zip(('U', 'S', 'Uc', 'Sc', 'free'),
                                  ('dU', 'dS', 'dUc', 'dSc', 'dFree')):
                d = int(r[field])
                v = orbits[r[tag]]
                assert check_route(x, m, tag, v[0]+v[1]) == (d, *v), (m, x, tag)
                lead, loop, uses, a, b, c, w = v
                if d < 0:
                    assert uses*13 == loop and a*13 == loop*5 and b*13 == loop*2
                else:
                    assert uses == 0 and 3*a == 6*b == loop
            counts['n'] += 1
            if clean:
                counts['clean'] += 1
                counts['strict'] += int(r['strict'])
                counts['need'] += int(r['need'])
                counts['out', r['dU']=='-1', r['dS']=='-1'] += 1
    assert next(rows, None) is None
    assert [counts[k] for k in ('n','clean','strict','need')] == [39559,28621,5,4]
    assert [counts['out', u, s] for u in (False,True) for s in (False,True)] == [28411,53,52,105]
    rollers.cache_clear()
    print('cell-by-cell census OK', counts['n'], 'x 5')


if __name__ == '__main__':
    audit_first()
