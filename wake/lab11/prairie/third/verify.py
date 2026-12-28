"""Read-only replay plus direct synchronous-pair audit."""
from collections import Counter
from pathlib import Path
from random import Random
import json
from world import line


def audit(d):
    rng = Random(d['seed'])

    def build():
        tables = []
        for _ in range(10):
            src = rng.sample(range(10), 3)
            bits = format(rng.randrange(256), '08b')[::-1]
            tables.append((src[::-1], bits))
        state = rng.randrange(1024)
        memo = {}

        def update(x):
            if x not in memo:
                s = format(x, '010b')[::-1]
                memo[x] = int(''.join(tab[int(''.join(s[j] for j in src), 2)]
                                      for src, tab in reversed(tables)), 2)
            return memo[x]
        return state, update

    a, send = build()
    w = []
    for _ in range(12):
        w.append(a % 2)
        a = send(a)
    assert ''.join(map(str, w)) == d['word']
    initial, update = build()

    def run(signal):
        x = initial
        for value in signal:
            x = update(x) ^ value
        for _ in range(1024):
            x = update(x)
        ring = {x}
        v = update(x)
        while v not in ring:
            ring.add(v)
            v = update(v)
        assert v == x
        return x, ring

    x, ring = run(w)
    y, _ = run(w[:1]+w[1:-1][::-1]+w[-1:])
    z, _ = run([0]*12)
    assert [x, y, z] == d['states']
    assert (y not in ring) == d['separate']

    def inspect(i, j):
        pairs, diff = {}, []
        while (i, j) not in pairs:
            pairs[i, j] = len(pairs)
            if i % 4 != j % 4:
                diff.append(len(pairs)-1)
            i, j = update(i), update(j)
        return [min(diff, default=-1), max(diff, default=-1) >= pairs[i, j]]

    assert (inspect(x, z)[0] != -1) == d['changed']
    equal = inspect(x, y)[0] == -1
    assert equal == d['same']
    expected = []
    if equal and x != y:
        for k in range(10):
            expected.append(inspect(x ^ 2**k, y ^ 2**k))
    assert expected == d['probes']


def summary(rows):
    counts = Counter()
    examples = {}
    for d in rows:
        w = d['word']
        p = d['probes']
        x, y, _ = d['states']
        counts['total'] += 1
        counts['changed'] += d['changed']
        counts['distinct_input'] += w[1:-1] != w[1:-1][::-1]
        counts['same_state'] += x == y
        counts['visible'] += not d['same']
        if p:
            counts['hidden'] += 1
            group = 'different_ring' if d['separate'] else 'phase'
            times = [t for t, _ in p if t >= 0]
            result = ('recurrent' if any(r for _, r in p) else
                      'transient' if times else 'silent')
            key = group + '_' + result
            counts[key] += 1
            examples.setdefault(key, d['seed'])
            counts['revealed'] += bool(times)
            counts['recurrent'] += result == 'recurrent'
            counts['revealing_sites'] += len(times)
            counts['recurrent_sites'] += sum(r for _, r in p)
            if times and min(times) > counts['max_earliest']:
                counts['max_earliest'] = min(times)
                examples['max_earliest'] = d['seed']
    print(dict(counts))
    print(examples)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run without optimization')
    raw = Path(__file__).with_name('data.jsonl').read_bytes().splitlines(True)
    assert len(raw) == 4096
    rows = []
    for seed, record in enumerate(raw, 31000):
        assert record == line(seed).encode(), seed
        rows.append(json.loads(record))
        audit(rows[-1])
    summary(rows)
    print('OK')
