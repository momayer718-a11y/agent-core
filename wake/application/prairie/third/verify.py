"""Read-only audit. No generator import."""
import json
from collections import Counter
from itertools import product
from pathlib import Path


def check(ok):
    if not ok:
        raise ValueError("audit mismatch")


def count(a):
    return {1: 0, 2: 1, 3: 3}[len(set(a))]


def word(xs):
    return ''.join(map(str, xs))


def audit(code, bits, block, oracle):
    domains = [[x for x in range(3) if int(x+1 == k) == b]
               for k, b in zip(code, bits)]
    inputs = list(product(*domains))
    data = block['witness']
    check(set(data) == {word(w) for w in inputs})
    local = {}
    scores = []
    losses = []
    for w in inputs:
        a = tuple(map(int, data[word(w)]))
        check(len(a) == 3)
        for i, y in enumerate(a):
            check(y in range(3) and y != w[i])
            check(local.setdefault((i, w[i]), y) == y)
        scores.append(count(a))
        if scores[-1] < oracle[w]:
            losses.append(word(w))

    # An integer bit per reachable local state chooses +1 or -1 cyclically.
    offsets = [[(i, x) for x in d] for i, d in enumerate(domains)]
    index = {k: j for j, k in enumerate(sum(offsets, []))}
    hist = Counter()
    for mask in range(1 << len(index)):
        values = []
        for w in inputs:
            picks = {(x + 1 + ((mask >> index[i, x]) & 1)) % 3
                     for i, x in enumerate(w)}
            values.append({1: 0, 2: 1, 3: 3}[len(picks)])
        hist[sum(values), min(values)] += 1
    check({'%d/%d' % k: v for k, v in hist.items()} == block['hist'])
    check((sum(scores), min(scores)) == max(hist))
    return scores, losses, max(m for s, m in hist), sum(hist.values())


worlds = list(product(range(3), repeat=3))
oracle = {w: max(count(a) for a in worlds if all(x != y for x, y in zip(w, a)))
          for w in worlds}
check(Counter(oracle.values()) == {3: 24, 1: 3})
rows = Path(__file__).with_name('census.jsonl').read_text().splitlines()
check(len(rows) == 64)
groups = Counter()
blocks = tables = 0
for code, line in zip(product(range(4), repeat=3), rows):
    row = json.loads(line)
    check(word(code) == row['code'])
    bits = list(product(*(range(2 if k else 1) for k in code)))
    check(set(row['blocks']) == set(map(word, bits)))
    scores, losses, floors = [], [], []
    for b in bits:
        s, l, f, n = audit(code, b, row['blocks'][word(b)], oracle)
        scores.extend(s)
        losses.extend(l)
        floors.append(f)
        blocks += 1
        tables += n
        if word(code) == '123':
            print(word(b), sum(s), l)
            check(sum(s) == [24, 8, 6, 3][sum(b)])
    check(len(scores) == 27 and min(scores) == min(floors) == 1)
    check(scores.count(0) == 0 and 75 - sum(scores) == 2 * len(losses))
    shape = tuple(sorted(Counter(k for k in code if k).values()))
    groups[shape, sum(scores), len(losses)] += 1
check(groups == {((),45,15):1, ((1,),57,9):9, ((2,),59,8):9,
                 ((1,1),63,6):18, ((3,),59,8):3, ((1,2),67,4):18,
                 ((1,1,1),69,3):6})
check((blocks, tables) == (343, 17576))
print(groups)
print('OK', len(rows), blocks, tables, sum(oracle.values()))
