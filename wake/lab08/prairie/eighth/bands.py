"""One or two adjacent levels per activity. Bits stand for whole deletion sets."""
from collections import Counter
from functools import cache

from census import pack, table


def layouts(d, n):
    if n == 0:
        yield ()
        return
    for tail in layouts(d, n-1):
        yield ((0, 0),) + tail
    for size in range(1, min(n, 2)+1):
        for gain in range(1, d):
            for tail in layouts(d, n-size):
                yield ((size, gain),) + tail


def encode(layout):
    return ' '.join(f'{w}{s}' if w else '-' for w, s in layout)


@cache
def masks(m):
    total = 1 << m
    all_sets = (1 << total)-1
    present = tuple(sum(1 << z for z in range(total) if not (z >> i & 1))
                    for i in range(m))
    sizes = tuple(sum(1 << z for z in range(total) if z.bit_count() == i)
                  for i in range(m+1))
    return all_sets, present, sizes


def failures(d, layout):
    # Position z in each integer is true iff zero can be reached under mask z.
    jobs = []
    m = 0
    for width, gain in layout:
        if width:
            jobs.extend([(m, gain)]*width)
            m += 1
        else:
            jobs.append((-1, 0))
    n = len(jobs)
    all_sets, present, _ = masks(m)
    graph = []
    for x, (i, gain) in enumerate(jobs, 1):
        target = x+gain
        if target > n:
            target = max(0, target-d)  # above the last site, the next descent is forced
        graph.append((x, max(0, x-d), target, present[i] if gain else 0))
    fixed = [all_sets] + [0]*n
    daily = fixed.copy()
    changed = True
    while changed:
        changed = False
        for x, low, high, on in graph:
            a = (fixed[low] & ~on) | (fixed[high] & on)
            b = (daily[low] & ~on) | (daily[high] if on else 0)
            if fixed[x] != a or daily[x] != b:
                changed = True
                fixed[x], daily[x] = a, b
    return m, fixed[n], daily[n]


def upward(m, bad):
    for i, on in enumerate(masks(m)[1]):
        bad |= (bad & on) << (1 << i)
    return bad


@cache
def resilience(m, bad):
    all_sets, present, sizes = masks(m)
    k = next(i for i, layer in enumerate(sizes) if layer & bad)
    if k <= 1:
        return k, k
    safe = all_sets ^ bad
    # Complements of maximal safe masks are the inclusion-minimal guarantees.
    maximal = safe
    for i, on in enumerate(present):
        maximal &= ~((safe >> (1 << i)) & on)
    groups = []
    while maximal:
        z = (maximal & -maximal).bit_length()-1
        groups.append(((1 << m)-1) ^ z)
        maximal &= maximal-1
    return k, pack(groups)


def enumerate_bands():
    hist, first = Counter(), {}
    for d in (3, 4):
        for n in range(2, 9):
            for layout in layouts(d, n):
                m, fixed, daily = failures(d, layout)
                closed = upward(m, fixed)
                assert closed | daily == daily
                k, b = resilience(m, closed)
                l, j = resilience(m, daily)
                assert k >= b >= j and k >= l >= j
                wide = int(any(w == 2 for w, s in layout))
                if not wide:
                    assert k == b == l == j
                hist[d, n, wide, k, b, l, j] += 1
                flags = {'K>L': k > l, 'B<K': b < k, 'J<L': j < l,
                         'B>J': b > j, 'fixed_daily_sets': closed != daily}
                for tag, ok in flags.items():
                    if ok and tag not in first:
                        first[tag] = (d, n, encode(layout), k, b, l, j)
    return {'bands.csv': 'd,N,wide,K,B,L,J,tables\n' +
            table((*r, c) for r, c in sorted(hist.items())),
            'bands_first.csv': 'case,d,N,layout,K,B,L,J\n' +
            table((tag, *v) for tag, v in sorted(first.items()))}


if __name__ == '__main__':
    for name, content in enumerate_bands().items():
        print(name)
        print(content, end='')
