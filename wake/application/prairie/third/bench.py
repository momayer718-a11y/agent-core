"""Generate the complete transcript census on standard output."""
import json
from collections import Counter, defaultdict
from itertools import product

slots = '012'
codes = ['000', '100', '010', '001']


def score(a):
    return sum(a.count(x) == 1 for x in a)


def solve(worlds):
    keys = sorted({(i, x) for w in worlds for i, x in enumerate(w)})
    hist = Counter()
    best = (-1, -1)
    for picks in product(*(slots.replace(x, '') for i, x in keys)):
        table = dict(zip(keys, picks))
        actions = [''.join(table[i, x] for i, x in enumerate(w)) for w in worlds]
        scores = list(map(score, actions))
        rank = sum(scores), min(scores)
        hist['%d/%d' % rank] += 1
        if rank > best:
            best = rank
            witness = dict(zip(worlds, actions))
    return dict(hist=hist, witness=witness)


def census():
    for c in product(range(4), repeat=3):
        blocks = defaultdict(list)
        for w in product(slots, repeat=3):
            bits = ''.join(codes[k][int(x)] for k, x in zip(c, w))
            blocks[bits].append(''.join(w))
        yield dict(code=''.join(map(str, c)),
                   blocks={b: solve(ws) for b, ws in blocks.items()})


if __name__ == '__main__':
    for row in census():
        print(json.dumps(row, sort_keys=True, separators=(',', ':')))
