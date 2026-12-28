"""Deterministic enumeration. Running this file creates new data only."""
import json
import struct
from itertools import combinations
from random import Random

U = range(1024)
METHODS = 'any shortest active distance yes no exact'.split()


def network(seed):
    r = Random(seed)
    rules = [[r.sample(range(10), 3), r.randrange(256)] for _ in range(10)]
    return rules, r.randrange(1024)


def step(y, rules):
    z = 0
    for i, ((a, b, c), table) in enumerate(rules):
        k = (y >> a & 1) + 2*(y >> b & 1) + 4*(y >> c & 1)
        z |= (table >> k & 1) << i
    return z


def trials(f):
    tail = list(U)
    for _ in range(11):
        tail = [f[t] for t in tail]
    return [[tail[t ^ ((y ^ t) & bit)] for y, t in enumerate(f)]
            for bit in [0] + [1 << i for i in range(10)]]


def sufficient(x, ok):
    # Propagate failing agreement masks to every subset.
    bad = [False]*1024
    for y in U:
        if not ok[y]:
            bad[1023 ^ y ^ x] = True
    for s in reversed(U):
        if bad[s]:
            t = s
            while t:
                bit = t & -t
                bad[s ^ bit] = True
                t -= bit
    return [not b for b in bad]


def score(x, active, ends):
    target = ends[0][x]
    ok = [v == target for v in ends[0]]
    hits = [sum(row[y] == target for row in ends[1:]) for y in U]
    good = sufficient(x, ok)
    tough = sufficient(x, [n == 10 for n in hits])
    keys = [s for s in U if s and good[s] and
            all(not good[s ^ (1 << i)] for i in range(10) if s >> i & 1)]
    hard = [s for s in keys if tough[s]]
    pairs = [(a, b) for a, b in combinations(keys, 2) if not a & b]
    both = [(a, b) for a, b in pairs if a & active and b & active]
    robust = [(a, b) for a, b in both if tough[a] and tough[b]]
    short = min(keys, key=lambda s: (s.bit_count(), s), default=None)
    dist = [(x ^ y).bit_count() for y in U]
    rates = [2*sum(ok[y] for y in U if dist[y] == d) >= dist.count(d)
             for d in range(11)]
    cm = {m: [0]*4 for m in METHODS}
    for y in U:
        delta = x ^ y
        preds = (any(not delta & s for s in keys),
                 short is not None and not delta & short,
                 not delta & active, rates[dist[y]], True, False, ok[y])
        for m, pred in zip(METHODS, preds):
            j = 0 if pred else 2
            cm[m][j] += hits[y]
            cm[m][j+1] += 10-hits[y]
    return dict(active=active, keys=keys, hard=hard, disjoint=len(pairs),
                qualified=len(both), moving=sum(not (a | b) & ~active for a, b in both),
                robust=len(robust), x_hits=hits[x], cm=cm,
                errors={m: v[1]+v[2] for m, v in cm.items()})


def run(seed):
    rules, start = network(seed)
    f = [step(y, rules) for y in U]
    path = []
    x = start
    while x not in path:
        path.append(x)
        x = f[x]
    cycle = path[path.index(x):]
    active = 0
    for y in cycle:
        active |= y ^ x
    ends = trials(f)
    entry = dict(seed=seed, rules=rules, path=path+[x], period=len(cycle),
                 target=ends[0][x])
    if active:
        entry.update(score(x, active, ends))
    data = b''.join(struct.pack('<1024H', *row) for row in ends)
    return entry, data.hex()


def summary(rows):
    osc = [r for r in rows if r['period'] > 1]
    print(len(rows), 'networks,', len(osc), 'oscillating')
    for k in ('disjoint', 'qualified', 'moving', 'robust'):
        print(k, sum(bool(r[k]) for r in osc), sum(r[k] for r in osc))
    for m in METHODS:
        print(m, *map(sum, zip(*(r['cm'][m] for r in osc))),
              sum(r['errors'][m] for r in osc))


if __name__ == '__main__':
    rows = []
    with open('networks.jsonl', 'x') as out:
        for batch in range(4):
            with open(f'ends{batch}.txt', 'x') as data:
                for i in range(64):
                    row, blob = run(29001 + 64*batch + i)
                    rows.append(row)
                    print(json.dumps(row, separators=(',', ':')), file=out)
                    print(blob, file=data)
    summary(rows)
