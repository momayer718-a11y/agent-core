"""Read-only replay with a second, coordinate-based evolution rule."""
import json
from collections import Counter
from pathlib import Path
from lattice import step, sites, run, encode
from random import Random

neighbors = []
for i in range(256):
    r, c = divmod(i, 16)
    neighbors.append([16*u+v for u in range(max(0,r-1), min(16,r+2))
                      for v in range(max(0,c-1), min(16,c+2)) if (u,v)!=(r,c)])


def reference(x):
    counts = Counter(j for i in sites(x) for j in neighbors[i])
    result = sum(1 << i for i,n in counts.items() if n == 3 or (n == 2 and x >> i & 1))
    if result != step(x):
        raise ValueError(hex(x))
    return result


def summary(rows):
    static = [r for r in rows if r['static']]
    pairs = [r for r in static if r['alternating']]
    eligible = [r for r in pairs if r['old']]
    print('all, static, pairs, eligible, stopped, mismatch, kept',
          len(rows), len(static), len(pairs), len(eligible),
          *(sum(bool(r[k]) for r in eligible) for k in ('stopped','mismatch','kept')))
    print('eligible records', eligible)
    for group in (static, pairs):
        counts = Counter()
        for row in group:
            rng = Random(row['seed'])
            for _ in range(256):
                rng.randrange(4)
            old = int(row['early'],16)
            x = old | sum(1<<i for i in range(256) if rng.randrange(4)==0)
            live = old
            for t in range(121):
                live &= x
                if t in (0,1,5,20,60,120):
                    counts[t] += bool(live)
                if t < 120:
                    x = step(x)
            if list(sites(live)) != row['old'] or x != int(row['end'],16):
                raise ValueError(row['seed'])
            overlap = old & x & int(row['prev'],16)
            counts['overlap'] += bool(overlap)
            counts['return_only'] += bool(overlap and not live)
        print('continuous and terminal overlap', counts)


if __name__ == '__main__':
    data = Path(__file__).with_name('trials.jsonl').read_bytes()
    replay = ''.join(encode(run(s, reference)) for s in range(7200,8200))
    if replay.encode() != data:
        raise SystemExit('replay mismatch')
    rows = [json.loads(line) for line in replay.splitlines()]
    summary(rows[:500])
    summary(rows[500:])
    print('verified 1000')
