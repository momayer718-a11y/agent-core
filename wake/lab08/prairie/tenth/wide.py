"""Enumerate the second grid using packed sets of whole future words."""
from collections import Counter
from functools import cache
from itertools import product

from tracks import Tracks, METRICS, representatives, table, effect, entry


def wide_cell(n, m=4):
    world = Tracks(n, m)
    futures = list(product(world.jobs, repeat=m))
    count = len(futures)
    powers = [len(world.jobs)**j for j in range(m+1)]

    @cache
    def reaches(due, new):
        # Old edges may expire. Any edge used again lasts to the end of F.
        graph = sum(due) | new
        world.prepare(graph)
        if not due:
            return world.reach[graph] & 1
        word = 0
        shift = powers[len(due)-1]
        for job in reversed(world.jobs):
            used = world.paths[graph][job][0]
            word = (word << shift) | reaches(due[1:], new | used)
        return word

    def future_indices(mask):
        for i, byte in enumerate(mask.to_bytes((count+7)//8, 'little')):
            while byte:
                yield 8*i+(byte & -byte).bit_length()-1
                byte &= byte-1

    enough = reaches((0,)*m, 0)
    first = Counter()
    times = {}
    witnesses = {}
    for p, mult in representatives(world, m):
        src = world.run((0,)*m+(1,), p)[0]
        upset = world.step(src, 0)[0]
        if world.connected(upset) & 1:
            first['unbroken'] += mult*count
            continue
        normal = world.step(src, 1)[0]
        arrivals = reaches(upset[:-1], 0)
        assert enough & ~arrivals == 0
        first['unrecovered'] += mult*(count-arrivals.bit_count())
        first['fresh_enough'] += mult*enough.bit_count()
        strict = arrivals & ~enough
        first['strict'] += mult*strict.bit_count()
        counter = Counter()
        for i in future_indices(strict):
            f = futures[i]
            a, x = world.run(upset, f)
            b, y = world.run(normal, f)
            record = world.rematch((a, b, x, y), p, f)
            counter[record] += mult
            level, same, ta, tb, loss = record[:5]
            key = level, effect(ta, tb)
            if key not in witnesses:
                witnesses[key] = p, f, record
            if ta == 0 < tb:
                witnesses.setdefault((level, 'protected'), (p, f, record))
            if tb == 0 < ta:
                witnesses.setdefault((level, 'lost_protection'), (p, f, record))
            if ta < tb and not loss:
                witnesses.setdefault((level, 'better_no_loss'), (p, f, record))
        for record, wt in counter.items():
            level, same, ta, tb = record[:4]
            assert not same or ta == tb
            assert level != 4
            row = entry(record)
            for gate in range(1, level+1):
                acc = times.setdefault((gate, ta, tb), [0]*len(row))
                for i, value in enumerate(row):
                    acc[i] += wt*value
        if len(world.moves) > 240000:
            world.moves.clear()
    reaches.cache_clear()
    assert sum(first.values()) == count**2
    assert first['strict'] == sum(v[0] for (g, a, b), v in times.items() if g == 1)
    cases = []
    for g in (1, 2, 3, 4):
        for label in ('better', 'equal', 'worse', 'protected', 'lost_protection', 'better_no_loss'):
            options = [v for (k, kind), v in witnesses.items() if k >= g and kind == label]
            if options:
                p, f, rec = min(options)
                cases.append((n, m, g, label, world.show(p), world.show(f), *rec))
    totals = (n, m, count**2, *(first[k] for k in ('unbroken', 'unrecovered', 'fresh_enough', 'strict')))
    joint = [(n, m, *k, *v) for k, v in sorted(times.items())]
    return totals, joint, cases


def extended():
    totals, joint, cases = [], [], []
    for n in (4, 5, 6):
        a, b, c = wide_cell(n)
        totals.append(a)
        joint.extend(b)
        cases.extend(c)
    return {
        'longer.csv': table('n,m,total,unbroken,unrecovered,fresh_enough,strict', totals),
        'long_times.csv': table('n,m,gate,experienced,control,'+METRICS, joint),
        'long_examples.csv': table('n,m,gate,event,P,F,deepest,same_routes,experienced,control,'
                                   +METRICS.split('other_gain_cases,')[1], cases)}


if __name__ == '__main__':
    print(extended()['longer.csv'])
