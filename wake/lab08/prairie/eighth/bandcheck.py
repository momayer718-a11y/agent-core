"""Independent enumeration by interval placements, simple paths and set coloring."""
from collections import Counter
from functools import cache
from itertools import product

import bands


def tilings(n, d):
    for starts in range(1 << (n-1)):
        if starts & (starts << 1):
            continue
        widths = [1 + (starts >> i & 1) for i in range(n)
                  if not (starts << 1) >> i & 1]
        for gains in product(*(range(w-1, d) for w in widths)):
            yield tuple((w if s else 0, s) for w, s in zip(widths, gains))


def routes(n, d, layout):
    site = [None]
    m = 0
    for w, s in layout:
        if w:
            site += [(1 << m, s)]*w
            m += 1
        else:
            site.append(None)
    assert len(site) == n+1

    # A zero-reaching path may be taken simple. Record both the forced
    # absences and the forced presences along that path, without folding levels.
    stack = [(n, 0, 0, 0)]
    fixed, daily = set(), set()
    while stack:
        x, seen, skip, keep = stack.pop()
        if x <= 0:
            daily.add(skip)
            if not (skip & keep):
                fixed.add(skip)
            continue
        if seen & (1 << x):
            continue
        seen |= 1 << x
        if x <= n and site[x]:
            bit, gain = site[x]
            stack.append((x+gain, seen, skip, keep | bit))
            stack.append((x-d, seen, skip | bit, keep))
        else:
            stack.append((x-d, seen, skip, keep))
    return m, fixed, daily


def minimal(family):
    return tuple(sorted(x for x in family if not any(y != x and y & x == y for y in family)))


@cache
def colors(m, edges):
    k = min(x.bit_count() for x in edges)
    if k <= 1:
        return k, k

    # Each cut must see every color. Fix colors on one edge up to relabeling.
    anchor = min(edges, key=int.bit_count)
    rest = [1 << i for i in range(m) if not anchor >> i & 1]
    base = [1 << i for i in range(m) if anchor >> i & 1]
    for count in range(k, 1, -1):
        for coloring in product(range(count), repeat=len(rest)+k-count):
            parts = base[:count]
            for bit, color in zip(base[count:]+rest, coloring):
                parts[color] |= bit
            if all(x & part for x in edges for part in parts):
                return k, count
    return k, 1


@cache
def closure(m, edges):
    return sum(1 << z for z in range(1 << m) if any(x & z == x for x in edges))


def audit():
    hist = Counter()
    tested = 0
    extreme = []
    for d in (3, 4):
        a, b = 1, d
        for n in range(2, 9):
            a, b = b, d*b+(d-1)*a
            number = 0
            for layout in tilings(n, d):
                number += 1
                m, fixed, daily = routes(n, d, layout)
                p, q = minimal(fixed), minimal(daily)
                k, h = colors(m, p)
                l, j = colors(m, q)
                m2, f, t = bands.failures(d, layout)
                assert m == m2
                assert closure(m, p) == bands.upward(m, f)
                assert closure(m, q) == t
                assert (k, h) == bands.resilience(m, closure(m, p))
                assert (l, j) == bands.resilience(m, t)
                assert all(((f >> (((1 << m)-1) ^ (1 << i))) & 1) for i in range(m))
                wide = int(any(w == 2 for w, s in layout))
                hist[d, n, wide, k, h, l, j] += 1
                if k-l >= 2:
                    extreme.append((d, n, bands.encode(layout), p, q))
            assert number == b
            tested += number
    return hist, tested, extreme


if __name__ == '__main__':
    h, total, examples = audit()
    print(total, examples)
