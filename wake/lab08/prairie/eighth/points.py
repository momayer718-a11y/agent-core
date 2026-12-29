"""Second calculation. Level zero is absorbing; bit i-1 denotes level i."""
from collections import Counter
from itertools import product
from math import ceil

import census


def states(mask):
    while mask:
        b = mask & -mask
        yield b.bit_length()
        mask -= b


def subcodes(g):
    # A proper subtable always sorts before the full tuple.
    result = {0: ()}
    for i, s in enumerate(g):
        result = {m | (bool(t) << i): p + (t,) for m, p in result.items()
                  for t in ((0, s) if s else (0,))}
    return result


def edges(d, g):
    n = len(g)
    a = (0,) + g + (0,)*(d-1)
    idle = tuple(max(0, i-d) for i in range(n+d))
    used = tuple(i+s if s else idle[i] for i, s in enumerate(a))
    return idle, used


def doomed(f):
    # All and only the states with a finite path to zero.
    bad = {0}
    while True:
        larger = bad | {x for x, y in enumerate(f) if y in bad}
        if larger == bad:
            return bad
        bad = larger


def orbit(f, start):
    reached = {start}
    while not (extra := {f[x] for x in reached} - reached) == set():
        reached |= extra
    while (image := {f[x] for x in reached}) != reached:
        reached = image
    return reached - {0}


def layers(idle, used):
    # Reverse shortest distances with an explicit route for each state.
    cost = [0] + [len(used)]*(len(used)-1)
    step = [0]*len(used)
    changed = True
    while changed:
        changed = False
        for x, y in enumerate(used):
            candidate, nxt = min((cost[y], y), (1+cost[idle[x]], idle[x]))
            if candidate < cost[x]:
                cost[x], step[x] = candidate, nxt
                changed = True
    return cost, step


def certificate(idle, used, start):
    cost, step = layers(idle, used)
    k = cost[start]
    seen, cut, x = set(), set(), start
    while x:
        assert x not in seen
        seen.add(x)
        if step[x] != used[x]:
            assert step[x] == idle[x]
            cut.add(x)
        x = step[x]
    assert len(cut) == k
    assert start in doomed([idle[i] if i in cut else y for i, y in enumerate(used)])
    packed = set()
    for j in range(1, k+1):
        group = {x for x, z in enumerate(idle) if cost[z] < j <= cost[x]}
        assert group and not packed.intersection(group)
        packed |= group
        # Arbitrary outsider schedules. Traverse both possible arrows.
        reach, waiting = {start}, [start]
        while waiting:
            x = waiting.pop()
            for y in ([used[x]] if x in group else [idle[x], used[x]]):
                assert y
                if y not in reach:
                    reach.add(y)
                    waiting.append(y)
    return k


def audit():
    results = Counter()
    counts, exits = Counter(), Counter()
    for d in (2, 3, 4):
        previous = {}
        total = checks = phases = 0
        for g in product(range(d), repeat=8):
            idle, used = edges(d, g)
            alive = 8 not in doomed(used)
            k = certificate(idle, used, 8)
            assert alive == bool(k)
            choices = subcodes(g)
            full = max(choices)
            w = int(alive)
            for m, h in choices.items():
                if 0 < m < full:
                    w = max(w, previous[h][0] + previous[choices[full ^ m]][0])
            previous[g] = w, alive
            live_masks = {m for m, h in choices.items() if previous[h][1]}
            assert (k, w, k) == census.scores(full, live_masks)
            assert alive == bool(census.walk(d, g, 8, full)[1])
            assert not alive or (w == k if d == 2 else w <= ceil(8/d)*k)
            counts[d, k, w, k] += 1
            total += 1
            checks += len(choices)
            if not alive:
                continue
            loop = orbit(used, 8)
            assert loop == set(census.walk(d, g, 8, full)[1])
            off = tuple(idle[x] if x in loop else y for x, y in enumerate(used))
            bad = doomed(off)
            keep = sum(1 << (x-1) for x in states(full) if x not in loop)
            single = True
            for x in loop | {8}:
                assert (x not in bad) == bool(census.walk(d, g, x, keep)[1])
                if x in loop and idle[x] != used[x]:
                    solo = list(used)
                    solo[x] = idle[x]
                    single &= x not in doomed(solo)
            assert single == loop.isdisjoint(bad)
            assert k < 2 or (single and 8 not in bad)
            phases += len(loop)
            tag = '0' if loop <= bad else '1' if single else 'mixed'
            exits[d, k, int(8 not in bad), tag] += 1
        results[d] = (total, checks, phases)
    return results, counts, exits


def extremal():
    rows = []
    for d in range(3, 13):
        for n in range(2, 65):
            g = [0]*n
            teams = [(n-1, n)] + [(a, a+1) for a in range(n-d, 0, -d)]
            assert len(teams) == ceil(n/d)
            assert len({x for team in teams for x in team}) == 2*len(teams)
            for a, b in teams:
                g[a-1], g[b-1] = 1, d-1
            idle, used = edges(d, tuple(g))
            assert certificate(idle, used, n) == 1
            failed = list(used)
            failed[n-1] = idle[n-1]
            assert n in doomed(failed)
            for pair in teams:
                alone = [y if x in pair else idle[x] for x, y in enumerate(used)]
                assert n not in doomed(alone)
            rows.append((d, n, len(teams), 1))
    return 'd,N,W,K\n' + census.table(rows)


if __name__ == '__main__':
    r, c, e = audit()
    print(r, c, e)
    print(len(extremal().splitlines())-1)
