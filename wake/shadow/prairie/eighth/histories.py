"""Enumerate observed prefixes, keeping paths distinct even at equal beliefs."""
from collections import defaultdict
from fractions import Fraction
from math import gcd
from policy import solve


def outcomes(w):
    return (w[:2] + (0, 0), (0, 0) + w[2:])


def compare(w, n, c, decision, branches):
    """Conditional cost of each action followed by optimal decisions."""
    def continuation(z):
        if n == 1:
            return 0
        value = 0
        for v in branches(z):
            factor = gcd(*v)
            if factor:
                value += factor * decision(tuple(x // factor for x in v), n - 1)[0]
        return value

    mass = sum(w)
    unit = mass * 64**(n - 1)
    risk = Fraction(8 * min(map(sum, outcomes(w))), mass)
    skip = risk + Fraction(continuation(w), unit)
    read = c + Fraction(sum(continuation(z) for z in outcomes(w)), unit)
    factor = gcd(*w)
    best, _, took = decision(tuple(x // factor for x in w), n)
    if min(read, skip) != Fraction(factor * best, unit) or took != (read < skip):
        raise ValueError('action mismatch')
    return risk, skip - read


def tally(c):
    groups = defaultdict(dict)
    counts = [0, 0, 0]  # tie, read, skip (index -1)
    masses = [0] * 9

    def collect(decision, branches):
        def visit(prev, t, path):
            for y, w in enumerate(branches(prev)):
                masses[t] += sum(w)
                history = path + str(y)
                risk, gap = compare(w, 9-t, c, decision, branches)
                sign = (gap > 0) - (gap < 0)
                counts[sign] += 1
                groups[t, risk].setdefault(sign, (history, gap))
                if t < 8:
                    if gap > 0:
                        for x, z in enumerate(outcomes(w)):
                            visit(z, t + 1, history + str(x))
                    else:
                        visit(w, t + 1, history + '-')
        visit((1, 1, 1, 1), 1, '')

    solve(1, c, capture=collect)
    if masses[1:] != [4 * 64**t for t in range(1, 9)]:
        raise ValueError('prefix mass mismatch')
    conflicts = sorted(k for k, g in groups.items() if 1 in g and -1 in g)
    record = [c, sum(counts), len(groups), len(conflicts), *counts]
    if conflicts:
        key = conflicts[0]
        return record + [*key, *groups[key][1], *groups[key][-1]]
    return record + [''] * 6


def rows():
    yield 'c,histories,groups,conflicts,ties,strict_read,strict_skip,t,risk,read_path,read_gap,skip_path,skip_gap'
    for c in range(1, 9):
        yield ','.join(map(str, tally(c)))


if __name__ == '__main__':
    print(*rows(), sep='\n')
