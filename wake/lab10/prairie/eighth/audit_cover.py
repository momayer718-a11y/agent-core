"""Reconstruct every removal at its actual time. No suffix normalization
is used to decide an outcome. The first slow step identifies the suffix
only afterwards, for comparison with the compact data.
"""
from collections import Counter
from math import lcm

from audit import check, exhaust, table, track
from audit_loss import arrangements, by_age, life

HISTORY = ('n,d,a,g1,b1,g2,b2,mask,need,choices,meet,live,full,'
           'active_all,entry_off_live,singles_live,phase_tests,phase_live')
SUFFIX = ('n,d,mask,weight,covered,meet,life,period,slow,slow_cycle,active,'
          'entry_off_live,singles_live,phase_live')


def encode(places):
    return sum(1 << (x//2) for x in places)


def make_histories(n, d, p, r):
    m = n//2
    length = lcm(p, m)
    step = p if r*2 != p else r
    unused = set(range(1 << m))
    while unused:
        bits = next(iter(unused))
        places = [x for x in range(1, n, 2) if bits & (1 << (x//2))]
        states = set()
        for t in range(length):
            ages = t % p, (t-r) % p
            old = sorted(by_age(n, d, a) for a in ages)
            idle = tuple(sorted((x-2*t) % n for x in places))
            states.add((d+1-min(ages), *old[0], *old[1], encode(idle), idle))
            if t % step == 0:
                unused.discard(encode(idle))
        yield states


def compare(n, d, states, counts, covered, suffixes, tests):
    first = min(states)
    base = first[:6]
    idle = first[6]
    meet = live = active_all = mask = 0
    actual = []
    for a, x, b, y, c, bits, sleepers in states:
        for stay in ((x, b), (y, c)):
            lanes = (stay,)+tuple((q, 0) for q in sleepers)
            h, cycle, hits, slow = track(n, d, a, lanes, 'fading')
            s = slow[0]-d
            source = encode((q-2*s) % n for q in sleepers)
            counts[source] += 1
            met = any(j > 0 for t, j in hits)
            start = len(h)-len(cycle)
            active = len({j for t, j in hits if t > start and j > 0})
            outcome = (int(met), -1 if cycle else len(h)-s, len(cycle),
                       len(slow), sum(t >= start for t in slow), active)
            check(suffixes.setdefault(source, outcome) == outcome, (n, d, source))
            meet += int(met)
            live += int(bool(cycle))
            active_all += int(bool(cycle) and active == len(sleepers))
            actual.append((a, lanes, cycle, source))
    # Compute the necessary bits independently from the old contact trains.
    p, _ = arrangements(n, d)
    for bead in ((base[1], base[2]), (base[3], base[4])):
        age, = [i for i in range(p) if by_age(n, d, i) == bead]
        for t in range(-age, lcm(n//2, p)-age, p):
            mask |= 1 << ((t+d) % (n//2))
    full = int(live == len(actual))
    check((base[5] & mask == mask) == bool(full), (n, d, base, mask))
    entry = singles = phases = survived = 0
    if full:
        for a, lanes, cycle, source in actual:
            covered[source] += 1
            off = tuple(range(1, len(lanes)))
            e = int(life(n, d, a, lanes, off) < 0)
            single = sum(life(n, d, a, lanes, (j,)) < 0 for j in off)
            passed = sum(life(n, d, ttl, b, off) < 0 for ttl, _, b in cycle)
            result = (e, single, passed)
            check(tests.setdefault(source, result) == result, (n, d, source))
            check(e and passed == len(cycle), ('all off', n, d, lanes))
            entry += e
            singles += single
            phases += len(cycle)
            survived += passed
    return (n, d, *base, mask, len(actual), meet, live, full,
            active_all, entry, singles, phases, survived)


def audit_all():
    histories = table('cover', HISTORY)
    tails = table('tail', SUFFIX)
    summary = Counter()
    for n in range(6, 25, 2):
        for d in range(1, min(9, n//2)):
            p, sizes = arrangements(n, d)
            rows = []
            counts, covered = Counter(), Counter()
            suffixes, tests = {}, {}
            for r in sizes:
                for states in make_histories(n, d, p, r):
                    rows.append(compare(n, d, states, counts, covered, suffixes, tests))
            for row in sorted(rows):
                check(next(histories) == row, row)
                summary.update(histories=1, choices=row[9], meet=row[10],
                               live=row[11], full=row[12], active=row[13],
                               entry=row[14], singles=row[15], phases=row[16],
                               survived=row[17], checks=row[9]*row[7].bit_count()*row[12])
            for z in sorted(counts):
                row = (n, d, z, counts[z], covered[z], *suffixes[z],
                       *tests.get(z, (-1, -1, -1)))
                check(next(tails) == row, row)
                if covered[z] and tests[z][1] != z.bit_count():
                    check((n, d) == (20, 8), row)
    exhaust(histories)
    exhaust(tails)
    check(summary == dict(histories=3632, choices=314336, meet=157168,
                          live=149732, full=111, active=149732, entry=6010,
                          singles=47388, phases=242096, survived=242096,
                          checks=48028), summary)
    return summary


if __name__ == '__main__':
    print(audit_all())
