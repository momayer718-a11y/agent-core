"""Post-hoc dissection of the 1,2,7 pattern. Retain A and B throughout."""
import json
from collections import Counter
from align import pack, tick
from trace import passes
from census import ones


def examine(stock, rows, focus=True):
    for i, j, _, _, _, sizes, hits, _ in rows:
        if not sizes[2] or (hits == [1, 2, 7]) != focus:
            continue
        p, q = pack(stock[i]), pack(stock[j])
        u, v, s = tick(p), tick(q), tick(p | q)
        ab = s & (u | v)
        patches = [0]
        for bit in ones(s ^ ab):
            patches += [x | bit for x in patches]
        good = [m for m, x in enumerate(patches) if passes(ab | x, 11)]
        yield [i, j, ab == u | v, sizes[2], good]


if __name__ == '__main__':
    with open('aligned.json') as f:
        pool = json.load(f)['pool']
    with open('paths.jsonl') as f:
        rows = list(examine(pool, map(json.loads, f)))
    with open('paths.jsonl') as f:
        extra = list(examine(pool, map(json.loads, f), False))
    print(len(extra), sum(2**n for i, j, same, n, good in extra))
    print(Counter((same, n, min(x.bit_count() for x in good)) for i, j, same, n, good in extra))
    with open('controls.jsonl', 'x') as f:
        for r in extra:
            print(json.dumps(r, separators=(',', ':')), file=f)
    with open('bridge.jsonl', 'x') as f:
        for r in rows:
            print(json.dumps(r, separators=(',', ':')), file=f)
    print(len(rows), sum(2**n for i, j, same, n, good in rows))
    print(Counter((same, n, min(x.bit_count() for x in good)) for i, j, same, n, good in rows))
    print(next(r for r in rows if r[:2] == [16, 447]))
