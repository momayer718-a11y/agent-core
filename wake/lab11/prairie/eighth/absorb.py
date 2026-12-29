"""Uniform independent site selection, exact five-clock absorption probabilities."""
from collections import defaultdict
from fractions import Fraction
from itertools import product


def normalize(p):
    return tuple((a - p[0]) % 5 for a in p)


def canonical(p):
    return min(normalize(q[i:] + q[:i]) for q in (p, p[::-1]) for i in range(5))


def stats(p):
    diffs = [(p[i] - p[i - 1]) % 5 for i in range(5)]
    return sum(diffs) // 5 - diffs.count(4), diffs.count(2) + diffs.count(3)


def options(p):
    for i in range(5):
        if any((p[i] - p[j]) % 5 == 1 for j in (i - 1, (i + 1) % 5)):
            yield p
        else:
            yield normalize(p[:i] + ((p[i] + 1) % 5,) + p[i + 1:])


def solve(states):
    # Rotation and reflection of the ring preserve the event of stopping.
    representatives = sorted(set(map(canonical, states)))
    index = {p: i for i, p in enumerate(representatives)}
    n = len(index)
    rows = [[Fraction(0)] * (n + 1) for _ in range(n)]
    for p, i in index.items():
        s, r = stats(p)
        if not r:
            rows[i][i] += 1
            rows[i][-1] += int(abs(s) == 1)
        else:
            rows[i][i] += 5
            for q in options(p):
                rows[i][index[canonical(q)]] -= 1
    for j in range(n):
        pivot = next(i for i in range(j, n) if rows[i][j])
        rows[j], rows[pivot] = rows[pivot], rows[j]
        c = rows[j][j]
        rows[j] = [x / c for x in rows[j]]
        for i in range(n):
            if i != j and rows[i][j]:
                c = rows[i][j]
                rows[i] = [a - c * b for a, b in zip(rows[i], rows[j])]
    return {p: rows[index[canonical(p)]][-1] for p in states}


def name(p):
    return ''.join(map(str, p))


def main():
    states = [(0,) + tail for tail in product(range(5), repeat=4)]
    chance = solve(states)
    groups = defaultdict(list)
    print('start S r probability_stop')
    for p in states:
        h = chance[p]
        assert 0 <= h <= 1 and 5 * h == sum(chance[q] for q in options(p))
        s, r = stats(p)
        if not r:
            assert h == int(all(q == p for q in options(p)))
        groups[s, r].append(p)
        print(name(p), s, r, h)
    gaps = []
    for key, group in sorted(groups.items()):
        lo = min(group, key=chance.get)
        hi = max(group, key=chance.get)
        gap = chance[hi] - chance[lo]
        print('group', *key, len(group), name(lo), name(hi), gap)
        gaps.append((-gap, key, lo, hi))
    value, key, lo, hi = min(gaps)
    print('widest', *key, name(lo), chance[lo], name(hi), chance[hi], -value)


if __name__ == '__main__':
    main()
