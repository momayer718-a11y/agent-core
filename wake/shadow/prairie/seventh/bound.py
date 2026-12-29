"""Finite arithmetic checks for the lower bound. No solver or stored graph input."""
from collections import Counter
from itertools import combinations
from math import comb
import json


def profiles(n, k, lo=1):
    if k == 1:
        if n >= lo:
            yield (n,)
        return
    for v in range(lo, 1+n//k):
        for rest in profiles(n-v, k-1, v):
            yield (v, *rest)


def added_cost(r, sizes, forced):
    """One initial edge, internal edges and one charge per ordinary vertex.

    Of the outside cliques, at most r-1-forced may have just the one charge.
    All other cliques pay at least one further unit per vertex.
    """
    more = max(0, len(sizes)-(r-1-forced))
    return 1+sum(comb(v+1, 2) for v in sizes)+sum(sizes[:more])


def bounds(n, r):
    rows = []
    best = [10**9]*3
    for blocks in range(1, r+1):
        minimum = [10**9]*3
        example = [None]*3
        count = 0
        for sizes in profiles(n-r-1, blocks):
            count += 1
            base = 1+sum(comb(v+1, 2) for v in sizes)
            for p in range(3):
                value = base+sum(sizes[:max(0, blocks-r+1+p)])
                if value < minimum[p]:
                    minimum[p], example[p] = value, sizes
                    best[p] = min(best[p], value)
        if count:
            for p in range(3):
                assert minimum[p] == added_cost(r, example[p], p)
            rows.append(dict(blocks=blocks, count=count, minimum=minimum, examples=example))
    return dict(minimum=best, profiles=rows)


def small(bound):
    # Vertices 0,1,2,3 induce just 01. The other three may be marked as excluded.
    edges = [(x, y) for x, y in combinations(range(7), 2) if y >= 4]
    assert len(edges) == 15
    all_four, witness = [], []
    for group in combinations(range(7), 4):
        incident = sum(1 << j for j, (x, y) in enumerate(edges) if x in group and y in group)
        if group[:2] == (0, 1):
            mask = sum(1 << j for j in group[2:])
            witness.append((incident, mask))
        else:
            all_four.append(incident)
    seen, valid = 0, 0
    minima = [10**9]*3
    examples = [None]*3
    wrong = []
    freq = Counter()
    for pattern in range(1 << 15):
        allowed = all(pattern & mask for mask in all_four)
        for outside in range(8):
            seen += 1
            if not allowed:
                continue
            valid += 1
            banned = outside << 4
            must = (1 << 7)-1
            for incident, mask in witness:
                if not (incident & pattern or mask & banned):
                    must &= mask
            assert not must & ~12  # the fixed witness still survives
            num = must.bit_count()
            freq[num] += 1
            cost = 1+pattern.bit_count()+outside.bit_count()
            for p in range(num+1):
                if cost < minima[p]:
                    minima[p], examples[p] = cost, [pattern, outside]
                if cost < bound[p]:
                    wrong.append((pattern, outside, p))
    return dict(checked=seen, valid=valid, by_mandatory=sorted(freq.items()),
                minimum=minima, examples=examples, violations=wrong)


def run():
    big = bounds(71, 8)
    reduced = bounds(7, 3)
    test = small(reduced['minimum'])
    return dict(main=big, miniature_bound=reduced, miniature=test)


if __name__ == '__main__':
    print(json.dumps(run(), sort_keys=True, separators=(',', ':')))
