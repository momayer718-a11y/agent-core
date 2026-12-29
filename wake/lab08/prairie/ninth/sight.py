"""Finite detour budgets. A shared random path priority resolves ties."""
from collections import Counter
from fractions import Fraction as Q
from functools import cache
from itertools import combinations, permutations, product
from math import comb, factorial

from distance import RADII, at_deadline, counts, sci, integer
from sand import csv_text


PAIRS = {e: 1 << i for i, e in enumerate(combinations(range(6), 2))}
TIPS = tuple(combinations(range(2, 6), 2))
ARMS = tuple(PAIRS[e] for e in [(0, 2), (0, 3), (1, 4), (1, 5)])
STAR = sum(ARMS)
INSIDE = ((0, 2), (0, 3), (2, 3), (1, 4), (1, 5), (4, 5))


def roads(pair):
    a, b = pair
    inside = set(range(6))-{a, b}
    for length in range(5):
        for middle in permutations(inside, length):
            chain = (a, *middle, b)
            mask = sum(PAIRS[tuple(sorted(e))] for e in zip(chain, chain[1:]))
            yield mask


ROADS = {e: tuple(roads(e)) for e in PAIRS}


@cache
def routes(graph, pair, h, r=1):
    # For distant tests a whole unbranched arm is a single link of length r.
    best = h
    choices = []
    for path in ROADS[pair]:
        if path & ~graph:
            continue
        cost = path.bit_count() + (r-1)*(path & STAR).bit_count()
        if cost < best:
            choices = []
            best = cost
        if cost == best:
            choices.append(path)
    return tuple(choices or [PAIRS[pair]])


@cache
def linked(graph):
    return any(not (path & ~graph) for path in ROADS[0, 1])


@cache
def coupling(a, b):
    # The earliest path in the union is uniformly distributed. If it only
    # serves one copy, the order on the other copy is still uniform.
    union = set(a) | set(b)
    law = Counter()
    for path in union:
        left = (path,) if path in a else a
        right = (path,) if path in b else b
        for x, y in product(left, right):
            law[x, y] += Q(1, len(union)*len(left)*len(right))
    assert sum(law.values()) == 1
    return tuple((x, y, v) for (x, y), v in law.items())


def gaps(m):
    # Collapse past words by the union of the job pairs themselves.
    outcomes = {0: 1}
    for _ in range(m):
        nxt = Counter()
        for state, weight in outcomes.items():
            for e in tuple(PAIRS.values())[1:]:
                nxt[state | e] += weight
        outcomes = nxt
    assert sum(outcomes.values()) == 14**m
    return sum(count for state, count in outcomes.items() if not linked(state))


def clocks(m):
    # A fixed partition into two triples. With h>=2 all shortest choices
    # inside a triple are unique and the same as for h=5.
    cases = Counter()
    for word in product(INSIDE, repeat=m):
        old = 1
        schedule = []
        for job in word:
            options = routes(old, job, 2)
            assert len(options) == 1 and options == routes(old, job, 5)
            path = options[0]
            assert not path & 1
            schedule = [x & ~path for x in schedule]+[path]
            old |= path
        if old == (STAR | 1):
            cases[tuple(schedule)] += 1
    return cases


def paired(m, h, pasts):
    @cache
    def search(due, missed, punctual):
        if not due:
            a = int(linked(missed))
            b = int(linked(punctual & ~1))
            return Q(a), Q(a*b)
        left = missed | sum(due)
        right = punctual | sum(due)
        # Each arm is needed and cannot be reopened by a tips-only order.
        if left & STAR != STAR:
            return Q(0), Q(0)
        restored, overlap = Q(0), Q(0)
        for pair in TIPS:
            for x, y, prob in coupling(routes(left, pair, h), routes(right, pair, h)):
                a, b = search(due[1:], missed | x, punctual | y)
                restored += prob*a
                overlap += prob*b
        return restored, overlap

    yes = same = Q(0)
    for due, count in pasts.items():
        x, y = search(due, 0, 1)
        yes += 6*count*x
        same += 6*count*y
    search.cache_clear()
    return yes, same


def six():
    rows = []
    for m in (4, 5):
        gap = gaps(m)*6**m
        cases = clocks(m)
        for h in range(1, 6):
            a, b = paired(m, h, cases)
            rows.append((m, h, 14**m*6**m, gap, a, b, a-b))
    return csv_text('m,h,total,gap,restored,also_punctual,strict', rows)


def partial(m, j):
    t = j-1
    missing = (4**(t+1)-1)//3
    return (6**t-missing)*6**(m-j) - (2**t-1)*2**(m-j)


def trial(r, h):
    # Count deadline prefixes by following the actual minimum-cost routes.
    # The first pair has already refreshed side 0. Side 1 is still pending.
    m = 4*r
    waiting = {STAR: Q(1)}
    done = Q(0)
    for j in range(2, 2*r+2):
        nxt = Counter()
        done *= 6
        for state, weight in waiting.items():
            for pair in TIPS:
                options = routes(state, pair, h, r)
                for path in options:
                    if path & ARMS[-1]:
                        assert path & ARMS[-2]
                        done += weight/len(options)
                    else:
                        nxt[state | path] += weight/len(options)
        waiting = nxt
        assert done+sum(waiting.values()) == 6**(j-1)
        yield j, done*6**(m-j)-(2**(j-1)-1)*2**(m-j)


def levels():
    rows = []
    for r in RADII:
        m = 4*r
        numerator, den, arms, _ = counts(r)
        for lo, hi, rule in ((1, 2*r, None), (2*r+1, 4*r, partial),
                             (4*r+1, 4*r+1, at_deadline)):
            favorable = 0
            if rule:
                for j in range(2, 2*r+2):
                    favorable += (2*comb(m-j, 2*r-1)*factorial(2*r)**2 * rule(m, j))
                favorable *= factorial(m)//4
            for h in range(lo, hi+1):
                assert (routes(STAR | 1, (2, 4), h, r) == (PAIRS[2, 4],)) == (rule is None)
                if rule:
                    # Path lengths on a star with one bridge, and on the
                    # six-cycle formed by a second disjoint bridge.
                    for extra in (0, PAIRS[2, 4], PAIRS[2, 4] | PAIRS[3, 5]):
                        for edge in TIPS:
                            assert routes(STAR | extra, edge, h, r) == routes(STAR | extra, edge, lo, r)
            if rule:
                for j, value in trial(r, lo):
                    assert value == rule(m, j)
            if lo == 4*r+1:
                assert favorable == numerator
            rows.append((r, lo, hi, integer(favorable), sci(favorable, den) if favorable else '0',
                         sci(favorable, arms) if favorable else '0'))
    return csv_text('r,min_h,max_h,strict_distant,rate_all,rate_arms', rows)


if __name__ == '__main__':
    print(six())
    print(levels())
