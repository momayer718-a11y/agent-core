"""Second implementation. Scores from literal lists of landings, no field imports."""
from itertools import accumulate
from random import Random
import json


def ensure(ok, label):
    if not ok:
        raise ValueError('independent ' + label)


def heights(seed, d):
    rng = Random(seed)
    return [30-3*abs(x-d)+rng.randrange(-1, 2) for x in range(11)]


def series(ground, inherited, moves):
    landed = [0] + list(accumulate(moves))
    old = list(accumulate(inherited))
    return [ground[abs(x)] + min(30, 10*old.count(x)) + min(3, landed[1:i+1].count(x))
            for i, x in enumerate(landed)]


def prefix(a, b, ys, zs):
    t = None
    for j in range(11):
        if ys[j] != zs[j] and t is None:
            t = j
        u = a[j] if j < len(a) else 0
        v = b[j] if j < len(b) else 0
        if u != v:
            return t, j+1, 'stop' if u*v == 0 else 'opposite'
        if not u:
            return t, None, 'same'
    raise ValueError('budget overflow')


def actual(prior, results):
    # Redundant order and parent specification to catch a miswired reconstruction.
    maps = [(307, 5, 1, 'KMB', 'TC'), (419, 6, -1, 'BMK', 'CT'),
            (523, 5, -1, 'MKB', 'CT'), (631, 6, 1, 'BKM', 'TC')]
    order = [(s, d, b, a) for stage in (0, 1, 2) for s, d, b, m, z in maps
             for a in ('O', m, z)[stage]]
    ensure(list(prior) == list(range(1, 25)), 'complete order')
    groups = {}
    for i, (s, d, body, arm) in enumerate(order, 1):
        r = prior[i]
        parent = {'K': 'O', 'M': 'O', 'T': 'K', 'C': 'B'}.get(arm)
        source, old = (None, []) if not parent else groups[s, parent][:2]
        if arm == 'M':
            old = [-x for x in old]
        ensure((s, d, body, arm, source) == tuple(r[k] for k in
               ('s', 'd', 'body', 'arm', 'source')), 'map or parent')
        limit = 3 if arm == 'O' else 10
        ground = heights(s, d)
        path, closed = [], False
        for request, reply in zip(r['commands'], r['events'], strict=True):
            accepted = request == '0' or (not closed and (request == '3' or
                                         (request in '12' and len(path) < limit)))
            if accepted and request in '12':
                path.append(body*(int(request)*2-3))
            if accepted and request == '3':
                closed = True
            y = series(ground, old, path)[-1]
            ensure(reply == [accepted, body*sum(path), y, limit-len(path), int(closed)], 'response')
        ys = series(ground, old, path)
        ensure(closed and path == r['path'] and ys == r['readings'], 'path')
        groups[s, arm] = (i, path, ys, old)
    for s, d, body, _, _ in maps:
        ground = heights(s, d)
        for name in ('KB', 'KM', 'TC'):
            left, right = (groups[s, arm] for arm in name)
            _, p, y, h = left
            _, q, z, g = right
            v = results[str(s)][name]
            ensure(prefix(p, q, y, z) == (v['signal'], v['decision'], v['kind']), 'timing')
            spots = [abs(x) for x in range(-10, 11) if
                     min(3, list(accumulate(h)).count(x)) != min(3, list(accumulate(g)).count(x))]
            ensure(min(spots, default=None) == v['earliest'], 'earliest possible signal')
            for label, (_, steps, ys, original), other in [(name[0], left, g), (name[1], right, h)]:
                alt = v[label]
                ensure(alt['swap'] == series(ground, other, steps), 'swap')
                ensure(alt['erased'] == series(ground, [], steps), 'erase')
                ensure(alt['body_only'] == series(ground, original, [-x for x in steps]), 'body')
                ensure(alt['joint_mirror'] == alt['original'] == ys, 'mirror')
    return len(prior)


def programs(ledger):
    seen = set()
    count = 0
    for line in ledger.splitlines():
        r = json.loads(line)
        seed, d, body, n, policy = (r[k] for k in ('seed', 'd', 'body', 'initial_budget', 'rule'))
        key = seed, d, body, n, policy
        ensure(key not in seen and seed in range(1, 257) and d in (5, 6)
               and body in (-1, 1) and n in (3, 10) and policy in ('blind', 'slope'), 'grid')
        seen.add(key)
        ground = heights(seed, d)
        paths, scores = {}, {}
        for arm in 'OKBMTCEF':
            code, score = r['outcomes'][arm]
            ensure(len(code) == (n if arm == 'O' else 10) and set(code) <= set('+-'),
                   'program actions')
            moves = [1 if c == '+' else -1 for c in code]
            parent = dict(K='O', M='O', T='K', C='B').get(arm)
            old = paths.get(parent, [])
            if arm == 'M':
                old = [-x for x in old]
            ys = series(ground, old, moves)
            ensure(ys[-1] == score, 'program score')
            generation = 1 if arm == 'O' else 2 if arm in 'KMB' else 3
            rng = Random(f'line07/{seed}/{generation}')
            for i, step in enumerate(moves):
                if i == 0 or policy == 'blind':
                    expected = body * (2*rng.randrange(2)-1)
                else:
                    expected = moves[i-1] * (-1 if ys[i-1] > ys[i] else 1)
                ensure(step == expected, 'rule')
            paths[arm], scores[arm] = moves, ys
            count += 1
        for label in ('KB', 'KM', 'TC'):
            a, b = label
            result = r['paired'][label]
            ensure(prefix(paths[a], paths[b], scores[a], scores[b]) ==
                   (result['signal'], result['decision'], result['kind']), 'program prefix')
            ensure(scores[a][-1]-scores[b][-1] == result['delta'], 'program yield')
        ensure(paths['E'] == paths['F'] and scores['E'] == scores['F'], 'forced clear')
    ensure(len(seen) == 4096, 'incomplete grid')
    return count
