"""Finite ternary controllers. No external input."""
from collections import defaultdict
from itertools import product
from random import Random

DEVICES = ('tap', 'dial', 'joint')
FIXED = {'full': 63, 'requests': 7, 'last': 8}


def traces(seed, n):
    rng = Random(seed)
    return [tuple(rng.randrange(3) for _ in range(8)) for _ in range(n)]


def run(device, seq):
    a = b = c = d = e = f = 0
    for i, u in enumerate(seq):
        mode = ('tap' if i < 8 else 'dial') if device == 'switch' else device
        y = (u + {'tap': c, 'dial': d, 'joint': b+d}[mode]) % 3
        yield (u, a, b, c, d, e, f), y
        a, b, c, d, e, f = u, a, b, y, d, e


def key(x, mask):
    return (x[0],) + tuple(v for i, v in enumerate(x[1:]) if mask >> i & 1)


def fit(rows, mask):
    groups = defaultdict(list)
    for x, y in rows:
        groups[key(x, mask)].append(y)
    return {k: v[0] for k, v in groups.items() if len(v) >= 2 and len(set(v)) == 1}


def score(rows, mask, table):
    counts = [0, 0, 0]
    for x, y in rows:
        pred = table.get(key(x, mask))
        counts[2 if pred is None else int(pred != y)] += 1
    return tuple(counts)


def choose(rows, split):
    def rank(mask):
        good, bad, _ = score(rows[split:], mask, fit(rows[:split], mask))
        return bad, -good, mask.bit_count(), mask
    return min(range(64), key=rank)


def prepare():
    lines = ['phase,device,policy,mask,correct,error,refuse']
    models = {}
    for phase, seed, n in [('dev', 317, 12), ('early', 9017, 64)]:
        seqs = traces(seed, n)
        for device in DEVICES:
            rows = [row for seq in seqs for row in run(device, seq)]
            split = 6*n
            models[device] = {}
            for policy, mask in (FIXED | {'learned': choose(rows, split)}).items():
                counts = score(rows[split:], mask, fit(rows[:split], mask))
                assert sum(counts) == 2*n
                lines.append(','.join(map(str, (phase, device, policy, mask, *counts))))
                models[device][policy] = mask, fit(rows, mask)
    return '\n'.join(lines)+'\n', models, set(seqs)


def evaluate(models, seen):
    seqs = [s for s in product(range(3), repeat=9) if all(s.count(i)==3 for i in range(3))]
    assert len(seqs) == 1680
    lines = ['scope,device,policy,correct,error,refuse']
    for scope, group in [('all', seqs), ('fresh', [s for s in seqs if s[:-1] not in seen])]:
        for device in (*DEVICES, 'switch'):
            rows = [list(run(device, s))[-1] for s in group]
            for policy, (mask, table) in models['tap' if device=='switch' else device].items():
                counts = score(rows, mask, table)
                assert sum(counts) == len(group)
                lines.append(','.join(map(str, (scope, device, policy, *counts))))
    return '\n'.join(lines)+'\n'
