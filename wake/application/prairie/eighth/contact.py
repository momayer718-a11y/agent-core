"""Enumerate terminal stroke counts by physical transitions. No external inputs."""
import itertools
import json
from collections import Counter
from functools import cache


def swaps(p):
    for i, (x, y) in enumerate(zip(p, p[1:])):
        if x > y:
            yield i, p[:i] + (y, x) + p[i+2:]


def solver(pigment, site, locked):
    @cache
    def solve(p, end):
        here = pigment[p[site]]
        counts = 0
        if end != here:
            counts |= solve(p, here) << 1
        for i, q in swaps(p):
            if locked and end != here and pigment[q[site]] != here:
                continue
            counts |= solve(q, end)
        return counts or 1  # bit d records a possible delivery of d units
    return solve


def rows():
    for n in range(2, 7):
        ps = list(itertools.permutations(range(n)))
        for tail in itertools.product(range(2), repeat=n-1):
            if not any(tail):
                continue
            col = (0,) + tail
            for site in range(n):
                live = solver(col, site, True)
                loose = solver(col, site, False)
                vals = [(live(p, col[p[site]]), loose(p, col[p[site]])) for p in ps]
                if max(f.cache_info().currsize for f in (live, loose)) >= 2_000_000:
                    raise RuntimeError("unresolved")
                yield dict(n=n, colour=''.join(map(str, col)), site=site+1,
                           single=col == tuple(sorted(col)),
                           locked=[x for x, _ in vals], cut=[y for _, y in vals])
                live.cache_clear()
                loose.cache_clear()


def stats(row):
    c = Counter()
    for x, y in zip(row['locked'], row['cut']):
        c['total'] += 1
        c['fixed'] += x.bit_count() == 1
        c['strong'] += strong(x, y)
        c['gaps'] += ((x & -x).bit_length() + x.bit_count() - 1 != x.bit_length())
        c['parity_gaps'] += ((x & -x).bit_length() + 2*x.bit_count()-2 != x.bit_length())
        c['reverse_strong'] = int(strong(x, y))
    return c


def strong(x, y):
    return x.bit_count() == 1 and x >= 4 and y & -y < x


if __name__ == '__main__':
    for row in rows():
        print(json.dumps({**row, **stats(row)}, separators=(',', ':')))
