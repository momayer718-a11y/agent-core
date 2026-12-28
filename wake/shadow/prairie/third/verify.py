"""Read-only replay plus independent local choice checks."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
from forage import record


def audit(n, pair, first):
    # first=None means separate stocks (also covers each private order).
    assert len(pair) == 2 and all(len(p) == len(set(p)) == 4 for p in pair)
    if first is not None:
        assert set(pair[0]).isdisjoint(pair[1])
    blocked = []
    for a, path in enumerate(pair):
        times = []
        for t, x in enumerate(path):
            src = path[t-1] if t else a+12
            def score(j):
                return sha256(('%d/%d/%d' % (n, src, j)).encode('ascii')).hexdigest(), j
            own = set(range(12)).difference(path[:t])
            taken = [] if first is None else pair[1-a][:t+int(first != a)]
            assert x == min(own.difference(taken), key=score)
            if min(own, key=score) in taken:
                times.append(t+1)
        blocked.append(times)
    return blocked


counts = Counter()
examples = {}
lines = Path(__file__).with_name('paths.jsonl').read_text().splitlines()
assert len(lines) == 4096
for n, line in enumerate(lines):
    r = json.loads(line)
    assert r == record(n) and r['solo'] == r['private_ab'] == r['private_ba']
    for k in ('solo', 'private_ab', 'private_ba'):
        audit(n, r[k], None)
    blocks = [audit(n, r[k], i) for i, k in enumerate(('ab', 'ba'))]
    s, u, v = [sum(min(p) < 2 for p in r[k]) for k in ('solo', 'ab', 'ba')]
    counts['solo%d_ab%d' % (s, u)] += 1
    if s == 0 and u == 2:
        counts['rescued_ab'] += 1
        if v == 2:
            counts['both_orders'] += 1
            strong = all(ts and ts[0] <= next(t for t, x in enumerate(p, 1) if x < 2)
                         for b, k in zip(blocks, ('ab', 'ba'))
                         for ts, p in zip(b, r[k]))
            counts['strong'] += int(strong)
            same = r['ab'] == r['ba']
            counts['same_paths'] += int(same)
            examples.setdefault(('rescue', same), (n, blocks))
        else:
            examples.setdefault('fragile', (n, blocks))
    if s == 2 and u == 0:
        examples.setdefault('reverse', (n, blocks))
print(counts, examples)
assert [counts[f'solo{s}_ab{u}'] for s in range(3) for u in range(3)] == [
    369, 553, 42, 1, 1323, 167, 0, 840, 801]
assert [counts[k] for k in ('rescued_ab', 'both_orders', 'strong', 'same_paths')] == [42, 23, 23, 17]
