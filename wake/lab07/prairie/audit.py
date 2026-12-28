"""Independent flat-grid replay and field counts. Run without -O."""
import json
import random
from pathlib import Path
from collections import Counter


def verify(row):
    r = random.Random(row['seed'])
    ground = [r.randint(0, 7) for _ in range(81)]
    starts = [(r.randint(0, 8), r.randrange(1, 8)) for _ in range(48)]

    def trace(h, x, y):
        for i in range(1, y+1):
            cost = [h[9*i+(x+d)%9] for d in (0, -1, 1)]
            if cost[0] > min(cost):
                x = (x + (-1 if cost[1] <= cost[2] else 1)) % 9
        return x

    e = row['exits']
    assert len(e) == 8
    for key, delta in [('empty', None), ('first', 0), ('final', 0),
                       ('remove', None), ('left', -4), ('right', 4),
                       ('leftReplay', -4), ('rightReplay', 4)]:
        h = ground.copy()
        if delta is not None:
            for (x, y), (j, k) in zip(starts[:24], row['early'], strict=True):
                assert k == y
                if delta == 0:
                    assert trace(h, x, y) == j
                h[9*y+(j+delta)%9] += 1
        if key not in ('empty', 'first'):
            for (x, y), (j, k) in zip(starts[24:], row['late'], strict=True):
                assert y == k
                if key == 'final':
                    assert trace(h, x, y) == j
                if key.endswith('Replay'):
                    j = trace(h, x, y)
                h[9*y+j] += 1
        assert sum(h)-sum(ground) == {'empty':0, 'first':24, 'remove':24}.get(key, 48)
        assert e[key] == [trace(h, i, 8) for i in range(9)]
    return {key: Counter(v) for key, v in e.items()}


def audit(name, start):
    total = Counter()
    details = []
    lines = Path(__file__).with_name(name+'.jsonl').read_text().splitlines()
    for seed, line in zip(range(start, start+100), lines, strict=True):
        row = json.loads(line)
        assert row['seed'] == seed
        c = verify(row)
        a, b, d = (c[k] for k in ('empty', 'first', 'final'))
        new = {i for i in b if not a[i] and b[i]>=3}
        live = {i for i in new if d[i]>=3}
        strict = live - set(c['remove']) - set(c['left']) - set(c['right'])
        replay = strict - set(c['leftReplay']) - set(c['rightReplay'])
        old = {i for i in a if a[i]>=3 and not b[i] and not d[i]}
        flags = dict(static=a==b==d, same1=a==b, same2=b==d,
                     transient=bool(new-live), vanished=bool(new-set(d)),
                     none=not live, live=bool(live), strict=bool(strict),
                     replay=bool(replay), abandoned=bool(old), both=bool(old and strict))
        total.update(flags)
        total.update(points=len(live), passed=len(strict), robust=len(replay))
        for i in sorted(live):
            details.append((seed, i, [c[k][i] for k in
                'empty first final remove left right leftReplay rightReplay'.split()], sorted(old)))
    print(name, dict(total))
    print(*details, sep='\n')


if __name__ == '__main__':
    audit('discover', 7000)
    if Path(__file__).with_name('hold.jsonl').exists():
        audit('hold', 7100)
