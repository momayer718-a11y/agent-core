"""Exact threshold intervals after a shared closure and a fresh visible start."""
from collections import Counter, defaultdict
from functools import cache
from itertools import permutations, product

from tracks import Tracks, bits, effect, table, time


def orbits(world, m):
    """All named prefixes modulo renaming, allowing 0 and 1 to swap too."""
    maps = []
    for tail in permutations(range(2, world.n)):
        for head in ((0, 1), (1, 0)):
            perm = head+tail
            maps.append({b: world.index[tuple(sorted((perm[u], perm[v])))]
                         for b, (u, v) in world.edges.items()})
    seen = set()
    for p in product(world.jobs, repeat=m):
        if p not in seen:
            variants = {tuple(mp[j] for j in p) for mp in maps}
            assert not seen.intersection(variants) and min(variants) == p
            yield p, len(variants)
            seen.update(variants)


def positions(mask, length):
    for i, v in enumerate(mask.to_bytes((length+7)//8, 'little')):
        for b in bits(v):
            yield 8*i+b.bit_length()-1


def base_tracks(past, unit):
    """An edge last used on day i of P may still appear on night i of F."""
    m = len(past)
    last = {}
    for i, used in enumerate(past, 1):
        for e in bits(used):
            last[e] = i
    return [(e, i, sum(unit >> (i-t) for t, route in enumerate(past[:i-1], 1)
                       if route & e)) for e, i in last.items()]


def state_at_nights(base, m, h):
    return tuple(sum(e for e, i, level in base if i > j or (i == j and level >= h))
                 for j in range(m+1))


def costs(a, b):
    plus = minus = 0
    for u, v in zip(a, b, strict=True):
        if u >= v:
            plus += u-v
        else:
            minus += v-u
    return plus, minus


def residual(route, e, i, L, r, unit):
    # Calendar of the first P, day 0, and the first F. e is never 01.
    return sum(unit >> (r+i-t) for t, step in enumerate(route, 1-L) if step & e)


def intervals(past, f1, f2, critical, schedule, lo, hi, L, r, unit):
    """Refine a first-episode interval only at exact post-season readouts."""
    if not critical:
        yield lo, hi, schedule, schedule
        return
    levels = []
    endpoints = {hi}
    for e, i in critical:
        if any(u & e for u in f1[:i]):
            # The base trajectory has already renewed it. With several
            # possible switches, keep it in case a previous one diverts F.
            if len(critical) == 1:
                continue
        x, y = (lo+residual(past+(0,)+w, e, i, L, r, unit) for w in (f1, f2))
        assert lo < min(x, y) <= max(x, y) < hi
        endpoints.update((x, y))
        levels.append((e, i, x, y))
    if not levels:
        yield lo, hi, schedule, schedule
        return
    left = lo
    for upper in sorted(endpoints):
        a, b = list(schedule), list(schedule)
        for e, i, x, y in levels:
            if x >= upper:
                a[i] |= e
            if y >= upper:
                b[i] |= e
        yield left, upper, tuple(a), tuple(b)
        left = upper


def season_cell(n, m):
    L = m+1
    r = m+(L+1)+1
    unit = 1 << (r+m+2*L)
    world = Tracks(n, m)
    paths, reach = world.paths, world.reach
    futures = list(product(world.jobs, repeat=m))
    size = len(futures)
    powers = [len(world.jobs)**j for j in range(m+1)]
    assert (unit >> L) >= unit >> (r-m-1)

    @cache
    def connected(schedule, renewed):
        g = schedule[0] | renewed
        world.prepare(g)
        if len(schedule) == 1:
            return reach[g] & 1
        result = 0
        shift = powers[len(schedule)-2]
        for j in reversed(world.jobs):
            result <<= shift
            result |= connected(schedule[1:], renewed | paths[g][j][0])
        return result

    def play(schedule, word, extra=0):
        used, paid, access = [], [], []
        for old, job in zip(schedule, word):
            g = old | extra
            if g not in paths:
                world.prepare(g)
            access.append(reach[g])
            u, c = paths[g][job]
            used.append(u)
            paid.append(c)
            extra |= u
        g = schedule[-1] | extra
        if g not in paths:
            world.prepare(g)
        access.append(reach[g])
        return tuple(used), paid, access

    fresh = connected((0,)*L, 0)
    cut = unit >> L
    hist = Counter()
    joint = defaultdict(lambda: [0]*9)
    shifts = Counter()
    examples = {}
    for p, mult in orbits(world, m):
        _, log = world.run((0,)*m+(1,), p)
        past = tuple(z[1] for z in log)
        if any(u & 1 for u in past):
            hist['unbroken'] += mult*unit*size
            continue
        hist['unbroken'] += mult*cut*size
        base = base_tracks(past, unit)
        # First-episode P levels lie on a much coarser grid than the
        # possible residue. 01 cannot survive the second absence.
        assert all(e != 1 and (not value or value >= 4*cut)
                   for e, i, value in base)
        ends = sorted({cut, unit} | {v for e, i, v in base if v > cut})
        valid = faster = slower = 0
        for lo, hi in zip(ends, ends[1:]):
            schedule = state_at_nights(base, m, hi)
            arrivals = connected(schedule, 0)
            assert not reach[schedule[0]] & 1 and not fresh & ~arrivals
            strict = arrivals & ~fresh
            valid |= strict
            scale = mult*(hi-lo)
            hist['unrecovered'] += scale*(size-arrivals.bit_count())
            hist['fresh_enough'] += scale*fresh.bit_count()
            hist['strict'] += scale*strict.bit_count()
            critical = [(e, i) for e, i, v in base if v == lo]
            for idx in positions(strict, size):
                f = futures[idx]
                initial = play(schedule, f)
                control = play(schedule, f, 1)
                assert initial[2][-1] & 1 and all(g & 1 for g in control[2])
                first_up, first_down = costs(initial[1], control[1])
                assert first_up > 0
                orig = time(initial[2])
                for low, high, aa, bb in intervals(past, initial[0], control[0],
                                                    critical, schedule, lo, hi, L, r, unit):
                    mass = mult*(high-low)
                    a = initial if aa == schedule else play(aa, f)
                    b = a if aa == bb else initial if bb == schedule else play(bb, f)
                    ta = orig if a is initial else time(a[2])
                    tb = ta if a is b else orig if b is initial else time(b[2])
                    assert ta and tb
                    if ta != orig or tb != orig:
                        shifts[low, high, orig, ta, tb] += mult
                    if ta < tb:
                        faster |= 1 << idx
                    if ta > tb:
                        slower |= 1 << idx
                    loss = gain = up = down = 0
                    if a is not b:
                        loss = sum((v & ~u & ~1).bit_count() for u, v in zip(a[2], b[2]))
                        gain = sum((u & ~v & ~1).bit_count() for u, v in zip(a[2], b[2]))
                        up, down = costs(a[1], b[1])
                    desc = effect(ta, tb)
                    if desc not in examples:
                        examples[desc] = (world.show(p), world.show(f), low, high, orig,
                                          ta, tb, loss, gain, first_up, first_down, up, down)
                    acc = joint[ta, tb]
                    acc[0] += mass
                    acc[1] += mass*(loss > 0)
                    acc[2] += mass*(gain > 0)
                    acc[3] += mass*loss
                    acc[4] += mass*gain
                    acc[5] += mass*first_up
                    acc[6] += mass*first_down
                    acc[7] += mass*up
                    acc[8] += mass*down
        for name, mask in (('any_strict', valid), ('any_better', faster),
                           ('any_worse', slower), ('both', faster & slower)):
            hist[name] += mult*mask.bit_count()
    for key, values in joint.items():
        hist[effect(*key)] += values[0]
    assert sum(hist[k] for k in ('unbroken','unrecovered','fresh_enough','strict')) == unit*size*size
    assert sum(v[0] for v in joint.values()) == hist['strict']
    assert sum((b-a)*v for (a,b,o,x,y),v in shifts.items() if x != y) == hist['better']+hist['worse']
    connected.cache_clear()
    row = (n, m, size*size, unit, *(hist[key] for key in HEAD.split(',')[4:]))
    return (row, [(n, m, *k, *v) for k, v in sorted(joint.items())],
            [(n, m, *k, v) for k, v in sorted(shifts.items())],
            [(n, m, k, *v) for k, v in sorted(examples.items())])


HEAD = ('n,m,words,unit,unbroken,unrecovered,fresh_enough,strict,better,equal,worse,'
        'any_strict,any_better,any_worse,both')
BILL = 'loss_days,gain_days,first_more,first_less,second_more,second_less'


def season_tables():
    totals, times, cuts, examples = [], [], [], []
    for n in (4, 5, 6):
        for m in (2, 3, 4):
            a, b, c, d = season_cell(n, m)
            totals.append(a)
            times.extend(b)
            cuts.extend(c)
            examples.extend(d)
    return {'season.csv': table(HEAD, totals),
            'season_times.csv': table('n,m,experienced,control,mass,loss_cases,gain_cases,'+BILL, times),
            'season_shifts.csv': table('n,m,low,high,reset,experienced,control,words', cuts),
            'season_examples.csv': table('n,m,event,P,F,low,high,reset,experienced,control,'+BILL,
                                         examples)}


if __name__ == '__main__':
    print(season_tables()['season.csv'])
