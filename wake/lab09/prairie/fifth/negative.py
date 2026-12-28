"""Apply every proper C subset to the matched failures."""
from align import pack, tick, pairs
from census import ones, budget, START, process_time
from trace import passes
from collections import Counter
import json


def records(d):
    pool = [tuple(map(tuple, g)) for g in d['pool']]
    seeds = list(map(pack, pool))
    after = list(map(tick, seeds))
    for z, (i, j) in enumerate(pairs(pool)):
        if d['codes'][2*z] == 'H':
            continue
        budget()
        ab = after[i] | after[j]
        s = tick(seeds[i] | seeds[j])
        c = s ^ ab
        if s & ab != ab or not 1 <= c.bit_count() <= 4:
            continue
        patches = [0]
        for b in ones(c):
            patches += [x | b for x in patches]
        good = [k for k, x in enumerate(patches[:-1]) if passes(ab | x, 11)]
        yield [i, j, c.bit_count(), good]


if __name__ == '__main__':
    with open('aligned.json') as f:
        rows = list(records(json.load(f)))
    with open('negative.jsonl', 'x') as f:
        for row in rows:
            print(json.dumps(row, separators=(',', ':')), file=f)
    print(len(rows), sum(2**n-1 for _, _, n, _ in rows))
    print(Counter((n, 0 in g, any(g)) for _, _, n, g in rows))
    print('examples', [r for r in rows if any(r[3])][:4])
    print('CPU seconds', process_time()-START)
