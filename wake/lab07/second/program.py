"""Matched deterministic controls. No external state or model calls."""
from collections import Counter
from functools import lru_cache
from random import Random
from field import stamp, value, readings, require, compare, side


@lru_cache(None)
def draws(s, generation, policy):
    r = Random(str((s, generation, policy, 'shared')))
    initial = r.choice([-1, 1])
    return initial, tuple(r.choice([-1, 1]) for _ in range(12))


def walk(s, g, policy, d, lag, old):
    initial, noise = draws(s, g, policy)
    x, direction = 0, initial
    own, total = Counter(), stamp(old)
    path, ys = [], []
    for t in range(13):
        ys.append(value(d, x, own if t < lag else total))
        if t == 12:
            break
        if policy == 'blind':
            direction = noise[t]
        elif t and ys[-1] < ys[-2]:
            direction *= -1
        path.append(direction)
        x += direction
        own[x] += 1
        total[x] += 1
    require(ys == readings(d, old, path, lag), 'online/offline mismatch')
    return path, ys


def opening(s, mode, policy, d, lag):
    if mode == 'natural':
        return walk(s, 1, policy, d, lag, [])[0]
    return [Random(str((s, 'mark'))).choice([-1, 1])] * (5 if mode == 'five' else d)


PAIRS = ('KM', 'KB', 'TC', 'TX', 'TE')


def trial(s, mode, policy, d, lag):
    def run(g, old):
        return walk(s, g, policy, d, lag, old)
    h = opening(s, mode, policy, d, lag)
    k, m, b = run(2, h), run(2, [-x for x in h]), run(2, [])
    other = s % 256 + 1
    donor = walk(other, 2, policy, d, lag, opening(other, mode, policy, d, lag))[0]
    require(len(donor) == len(k[0]) == 12, 'unequal donor length')
    paths = dict(K=k, M=m, B=b, T=run(3, k[0]), C=run(3, b[0]),
                 X=run(3, donor), E=run(3, []))
    contrasts = {}
    for pair in PAIRS:
        (p, ys), (q, zs) = [paths[j] for j in pair]
        a = compare(p, q, ys, zs)
        require(not a['early'], 'divergence without information')
        if policy == 'blind':
            require(p == q, 'blind route changed')
        if a['action']:
            i = a['action'] - 1
            require(i >= 1 and ((ys[i] < ys[i-1]) != (zs[i] < zs[i-1])),
                    'different actions need different decline tests')
        contrasts[pair] = a
    require(not contrasts['TC']['action'] or contrasts['KB']['action'], 'missing mediator')
    return h, donor, paths, contrasts


def encode(path):
    return ''.join('+' if x == 1 else '-' for x in path)


def cell(policy, mode, d, lag):
    stats = {p: {k: Counter() for k in ('signal', 'action', 'delta', 'changed_delta')}
             for p in PAIRS}
    counts = Counter()
    rows = []
    for s in range(1, 257):
        h, donor, paths, contrasts = trial(s, mode, policy, d, lag)
        counts['neutral'] += not side(h)
        counts['same_donor_path'] += donor == paths['K'][0]
        for label, (path, ys) in paths.items():
            counts[label+'_gain'] += ys[-1] > readings(d, [], path)[-1]
        for p, a in contrasts.items():
            for key in ('signal', 'action', 'delta'):
                stats[p][key][str(a[key])] += 1
            if a['action']:
                stats[p]['changed_delta'][str(a['delta'])] += 1
            counts[p+'_changed'] += a['action'] is not None
            counts[p+'_switch'] += a['switch']
        rows.append([policy, mode, d, lag, s, encode(h), encode(donor)] +
                    [encode(paths[j][0]) for j in 'KMBTCXE'])
    return dict(policy=policy, mode=mode, d=d, lag=lag, n=256,
                counts=counts, hist=stats), rows


def simulate():
    import json
    rows, cells = [], []
    old = Counter()
    for policy in ('blind', 'slope'):
        for mode in ('natural', 'five', 'peak'):
            for d in range(4, 8):
                for lag in (0, 2):
                    stats, batch = cell(policy, mode, d, lag)
                    cells.append(stats)
                    rows.extend(batch)
                    if policy == 'slope' and mode == 'five' and lag == 0:
                        for row in batch:
                            if 4 + row[4] % 3 == d:
                                old['n'] += 1
                                old['KM'] += row[7] != row[8]
                                old['KB'] += row[7] != row[9]
                                old['TC'] += row[10] != row[11]
                                old['TX_matched'] += row[10] != row[12]
                                # In the legacy study each donor walked on its own terrain.
                                j = row[4] % 256 + 1
                                dj = 4 + j % 3
                                opening_j = opening(j, mode, policy, dj, 0)
                                donor_j = walk(j, 2, policy, dj, 0, opening_j)[0]
                                x = encode(walk(row[4], 3, policy, d, 0, donor_j)[0])
                                old['TX'] += row[10] != x
                                old['X_changed'] += row[12] != x
                                if row[10] != row[11]:
                                    a = trial(row[4], mode, policy, d, lag)[3]['TC']
                                    require(a['action'] == 7 and a['delta'] == 0, 'legacy timing')
    require(old == dict(n=256, KM=85, KB=44, TC=24, TX=72,
                        TX_matched=30, X_changed=64), 'legacy totals')
    ledger = ''.join(json.dumps(r, separators=(',', ':')) + '\n' for r in rows)
    return dict(rows=len(rows), legacy=old, cells=cells), ledger
