"""Follow a single lost opportunity to a repeated board, not a speed threshold."""
from collections import Counter
from functools import cache
from itertools import product
from phases import lanes, pack, reflect, scalar, unpack
from traffic import tick


def orbit(n, state, limit):
    cars = sum(x.bit_count() for x in state)
    seen = {state: (0, 0)}
    missed = 0
    for t in range(1, limit+1):
        state, moved = tick(n, state)
        missed += cars-moved
        if state in seen:
            start, past = seen[state]
            loss = missed-past
            period = t-start
            kind = 'full' if not loss else ('stop' if loss == period*cars else 'slow')
            return kind, start, period, loss, past
        seen[state] = t, missed
    return 'unknown', -1, 0, -1, missed


def patterns(n):
    """All immediately free boards exactly once. Rows hold east, columns south."""
    configurations = []
    for mask in range(1 << n):
        if not mask & ((mask << 1) | (mask >> (n-1))):
            configurations.append([j for j in range(n) if mask >> j & 1])

    @cache
    def options(lane, east, forbidden):
        results = []
        for ps in configurations:
            support = sum(1 << p for p in ps)
            if not support & forbidden:
                cells = [lane*n+(p-lane) % n if east else (p-lane) % n*n+lane for p in ps]
                results.append((sum(1 << i for i in cells), support))
        return results

    @cache
    def souths(forbidden):
        return [[v for v, _ in options(c, False, forbidden)] for c in range(n)]

    for rows in product(*(options(r, True, 0) for r in range(n))):
        phases = e = 0
        for bits, ps in rows:
            e |= bits
            phases |= ps
        forbidden = phases | ((phases << 1) & ((1 << n)-1)) | (phases >> (n-1))
        for cols in product(*souths(forbidden)):
            yield e, sum(cols)


def direct(n, prefix=()):
    """Build a board by rows. Any subset of a free board is free."""
    if len(prefix) == n*n:
        yield pack(prefix)
        return
    for row in product(range(3), repeat=n):
        part = prefix+row
        b = part+(0,)*(n*n-len(part))
        cars = n*n-b.count(0)
        for _ in range(n):
            b, moves = scalar(n, b)
            if moves != cars:
                break
        else:
            yield from direct(n, part)


def exhaustive():
    yield 'n target cars result count max_pre max_period witness'.split()
    for n in (3, 4, 5):
        remaining = set(direct(n)) if n <= 4 else None
        count, pre, period = Counter(), Counter(), Counter()
        examples = {}
        for st in patterns(n):
            e, s = st
            if remaining is not None:
                remaining.remove(st)
            cars = e.bit_count()+s.bit_count()
            assert not e & s
            east, south = e >> (n-1) & 1, s >> (n*n-n) & 1
            assert not (east and south)
            target = 'E' if east else ('S' if south else 'none')
            after, moved = tick(n, st, 1)
            assert (moved == cars) == (target == 'none')
            kind, lead, length, loss, _ = orbit(n, after, 1024)
            key = target, cars, kind
            count[key] += 1
            pre[key] = max(pre[key], lead)
            period[key] = max(period[key], length)
            if kind != 'full':
                board = ''.join(map(str, unpack(n, st)))
                examples[key] = min(board, examples.get(key, board))
        assert not remaining
        for key in sorted(count):
            yield [n, *key, count[key], pre[key], period[key], examples.get(key, '')]


def band(n, k, style):
    south = [j*n//k if style == 'even' else 3*j for j in range(k)]
    east = [p+1 for p in south]
    return pack([1 if (i+j) % n in east else 2 if (i+j) % n in south else 0
                 for i in range(n) for j in range(n)])


def probes():
    yield 'n k style target cars initial_loss result pre period cycle_loss pre_loss'.split()
    for n in range(3, 61, 3):
        groups = [(n//3, 'max')]
        if n in (24, 48, 60):
            groups += list(product(range(1, n//3), ('tight', 'even')))
        for k, style in groups:
            st = band(n, k, style)
            cars = 2*n*k
            assert lanes(n, st) == (k,)*(2*n)
            assert orbit(n, st, n)[0] == 'full'
            for target, gate in (('E', 4), ('S', 2), ('none', 1), ('mirror', 0)):
                x = reflect(n, st) if target == 'mirror' else st
                after, steps = tick(n, x, gate)
                assert lanes(n, after) == (k,)*(2*n)
                assert (cars == steps) == (target == 'none')
                stats = orbit(n, after, 1024 if n <= 12 else 8192)
                yield [n, k, style, target, cars, cars-steps, *stats]
