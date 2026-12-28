"""Whole-side deletions and partitions one tick later."""
from align import H, tick, pack
from census import ones, budget, START, process_time
from collections import Counter
import json


def passes(x, n):
    for _ in range(n):
        x = tick(x)
    return x == H


def route(fixed, other):
    # Bit positions in other in increasing row, then column order.
    states = [fixed]
    for z in ones(other):
        states += [s | z for s in states]
    good = {i for i, s in enumerate(states) if passes(s, 12)}
    assert {0, len(states)-1} <= good
    seen = {0}
    for k in sorted(good):
        if any(k ^ z in seen for z in ones(k)):
            seen.add(k)
    return [sorted(good), len(states)-1 in seen, len(states) == len(good),
            sum(len(states)-1-z in good for z in ones(len(states)-1))]


def trace(d):
    for i, j, t in d['hits']:
        if t > 12:
            continue
        budget()
        p, q = pack(d['pool'][i]), pack(d['pool'][j])
        a, b, s = tick(p), tick(q), tick(p | q)
        assert not a & b & s
        groups = [s & a, s & b, s & ~(a | b)]
        good = [m for m in range(8) if passes(sum(x for h, x in enumerate(groups) if m >> h & 1), 11)]
        early = None
        for u in range(1, t):
            if s in (a, b):
                early = [u, 'P' if s == a else 'Q']
                break
            a, b, s = tick(a), tick(b), tick(s)
        yield [i, j, t, route(p, q), route(q, p),
               list(map(int.bit_count, groups)), good, early]


def report(d, runs):
    all_fail = set()
    for i, j, _, a, b, *_ in runs:
        if not a[3]+b[3]:
            all_fail.add(pack(d['pool'][i]) | pack(d['pool'][j]))
    print('route counts', Counter(a[1]+b[1] for _, _, _, a, b, *_ in runs),
          Counter(a[2]+b[2] for _, _, _, a, b, *_ in runs), 'fragile states', len(all_fail))
    print('early', Counter(t[1] if t else None for *_, t in runs))
    print('by group', Counter((bool(g[2]), tuple(m)) for *_, g, m, t in runs))
    for row in [next((r for r in runs if mask in r[6]), None) for mask in (4,)]:
        print(row)
    print('CPU seconds', process_time()-START)


if __name__ == '__main__':
    with open('aligned.json') as f:
        d = json.load(f)
    runs = list(trace(d))
    with open('paths.jsonl', 'x') as f:
        for row in runs:
            print(json.dumps(row, separators=(',', ':')), file=f)
    report(d, runs)
