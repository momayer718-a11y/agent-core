"""Exhaustive dormant pools. Reuse a suffix only at the last old contact."""
from collections import Counter
from math import gcd

from fading import fly
from removal import founders
from single import render


def positions(mask):
    return tuple(2*i+1 for i in range(mask.bit_length()) if (mask >> i) & 1)


def shift(mask, m, step):
    # Bit z denotes the odd forward gap 2z+1.
    step %= m
    return ((mask >> step) | (mask << (m-step))) & ((1 << m)-1)


def anchor(n, d, a, kept):
    x, b = kept
    if b == a-1:
        return b-d
    return next(t for t in range(1, a) if (x-2*t-min(t, b)) % n == 0)


def tail_state(d, mask):
    return (d+1, ((0, d),)+tuple((x, 0) for x in positions(mask)))


def summarize(n, d, mask):
    u = fly(n, d, tail_state(d, mask))
    c = u.cycle()
    active = sum(any(lanes[j][0] == 0 for _, lanes in c)
                 for j in range(1, mask.bit_count()+1))
    return int(bool(u.first)), u.life(), u.length(), u.slow(), u.slow_cycle(), active


def ablate(n, d, mask):
    s = tail_state(d, mask)
    c = fly(n, d, s).cycle()
    all_off = (1 << len(s[1]))-2
    entry = int(fly(n, d, s, all_off).life() < 0)
    single = sum(fly(n, d, s, 1 << j).life() < 0 for j in range(1, len(s[1])))
    phases = sum(fly(n, d, phase, all_off).life() < 0 for phase in c)
    return entry, single, phases


def orbit(graph, m, state, mask):
    result = []
    s, bits = state, mask
    while True:
        result.append((s, bits))
        s, bits = graph[s], shift(bits, m, 1)
        if s == state and bits == mask:
            return result
        if len(result) >= 100000:
            raise RuntimeError("history cutoff")


def required(n, d, state, g):
    a, old = state
    residues = {(anchor(n, d, a, bead)+d) % g for bead in old}
    return sum(1 << i for i in range(n//2) if i % g in residues)


COVER = ('n,d,a,g1,b1,g2,b2,mask,need,choices,meet,live,full,'
         'active_all,entry_off_live,singles_live,phase_tests,phase_live')
TAIL = ('n,d,mask,weight,covered,meet,life,period,slow,slow_cycle,active,'
        'entry_off_live,singles_live,phase_live')


def sweep():
    histories, tails = [], []
    count = 0
    for n in range(6, 25, 2):
        m = n//2
        for d in range(1, min(m, 9)):
            _, _, _, graph = founders(n, d)
            if not graph:
                continue
            count += len(graph)*2*(1 << m)
            if count > 5000000:
                raise RuntimeError("denominator limit")
            # Each moving old lane is braked exactly d steps between hits.
            g = gcd(m, d//2)
            offsets = {state: [anchor(n, d, state[0], z) for z in state[1]]
                       for state in graph}
            cache, controls = {}, {}
            freq, covered = Counter(), Counter()
            seen = set()
            for state in sorted(graph):
                for mask in range(1 << m):
                    if (state, mask) in seen:
                        continue
                    group = orbit(graph, m, state, mask)
                    seen.update(group)
                    keys = [shift(bits, m, t) for s, bits in group for t in offsets[s]]
                    meet = live = all_active = 0
                    for z in keys:
                        freq[z] += 1
                        if z not in cache:
                            cache[z] = summarize(n, d, z)
                        hit, life, length, slow, sc, active = cache[z]
                        meet += hit
                        live += int(life < 0)
                        all_active += int(life < 0 and active == mask.bit_count())
                    full = int(live == len(keys))
                    entry = singles = tests = phases = 0
                    if full:
                        for z in keys:
                            covered[z] += 1
                            if z not in controls:
                                controls[z] = ablate(n, d, z)
                            e, v, p = controls[z]
                            entry += e
                            singles += v
                            tests += cache[z][2]
                            phases += p
                    a, (one, two) = state
                    histories.append((n, d, a, *one, *two, mask,
                                      required(n, d, state, g), len(keys), meet,
                                      live, full, all_active, entry, singles,
                                      tests, phases))
            for z in sorted(cache):
                tails.append((n, d, z, freq[z], covered[z], *cache[z],
                              *controls.get(z, (-1, -1, -1))))
    if sum(r[9] for r in histories) != count:
        raise AssertionError("missing departures")
    return [('cover', histories, COVER), ('tail', tails, TAIL)]


if __name__ == '__main__':
    tables = sweep()
    for name, data, header in tables:
        with open(name+'.csv', 'w', encoding='utf-8', newline='') as f:
            f.write(render(data, header))
        print(name, len(data))
    rows = tables[0][1]
    full = [r for r in rows if r[12]]
    print('all', [sum(z) for z in list(zip(*rows))[9:]])
    print('covered', len(full), [sum(z) for z in list(zip(*full))[9:]])
    print('singles', sum(r[9]*r[7].bit_count() for r in full))
    print('mismatches', [r for r in rows if r[12] != (r[7]&r[8] == r[8])][:4])
    print('per installation', Counter((r[0], r[1]) for r in full))
