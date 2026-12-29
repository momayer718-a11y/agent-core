"""Blind four-address tests. No file access. Physical positions are 10*group+index."""
from collections import Counter
from itertools import combinations
from math import comb
import json

U = tuple(range(9, 80))
FULL = (1 << 10) - 1


def give(mask):
    count = mask.bit_count()
    if count >= 9:
        return FULL
    if count == 8:
        return FULL ^ mask
    return 0


def masks(shift, cuts):
    state = (511,) + (0,) * 7
    yield state
    for step in range(1, 17):
        out = tuple(map(give, state))
        new = [out[i-shift] | out[i-shift-1] for i in range(8)]
        if step == 1:
            for p in cuts:
                new[p//10] &= ~(1 << (p % 10))
        state = tuple(new)
        yield state


def by_votes(shift, cuts):
    # Separate implementation, building edges from each sender.
    src = [[] for _ in range(80)]
    for p in range(80):
        group, index = divmod(p, 10)
        for gap in (shift, shift+1):
            src[p].append(tuple(((group+gap) % 8)*10+j for j in range(10) if j != index))
    on = set(range(9))
    yield on
    for t in range(1, 17):
        counts = [[0]*80, [0]*80]
        for p in on:
            for lane, ends in enumerate(src[p]):
                for dest in ends:
                    counts[lane][dest] += 1
        on = {p for p, (a, b) in enumerate(zip(*counts)) if max(a, b) >= 8}
        if t == 1:
            on.difference_update(cuts)
        yield on


def trace(shift, cuts):
    bits = []
    for row, marked in zip(masks(shift, cuts), by_votes(shift, cuts), strict=True):
        assert {p for p in range(80) if row[p//10] >> (p % 10) & 1} == marked
        bits.append(str(int(0 in marked)))
    return ''.join(bits)


def orbit(shift, cut):
    a = b = 0
    for p in cut:
        if p//10 == shift:
            a |= 1 << (p % 10)
        elif p//10 == shift+1:
            b |= 1 << (p % 10)
    return a.bit_count(), b.bit_count(), (a & b).bit_count()


def enumerate_tests(shift):
    counts, known, mistakes = Counter(), Counter(), Counter()
    records = {}
    for cut in combinations(range(80), 4):
        key = orbit(shift, cut)
        a, b, overlap = key
        if key not in records:
            records[key] = {'first': cut, 'x': trace(shift, cut)}
        failed = records[key]['x'][-1] == '0'
        counts[key] += 1
        known[sum(p < 9 for p in cut), failed] += 1
        for label, pred in (('inside', a+b == 4), ('split', a == b == 2)):
            if failed != pred:
                mistakes[label, 'fp' if pred else 'fn'] += 1
    assert sum(counts.values()) == comb(80, 4)
    rows = []
    for (a, b, c), count in sorted(counts.items()):
        expected = (comb(10, a)*comb(a, c)*comb(10-a, b-c)*comb(60, 4-a-b))
        assert count == expected
        rows.append(dict(orbit=[a, b, c], count=count, **records[a, b, c]))
    return {
        'no_cut_x': trace(shift, ()),
        'rows': rows,
        'delivered_failed_by_number_known': [[known[k, False], known[k, True]] for k in range(5)],
        'errors': {label: {kind: mistakes[label, kind] for kind in ('fp', 'fn')}
                   for label in ('inside', 'split')},
    }


def piles(r):
    return [U[i::r] for i in range(r)]


def pairs(r):
    return [edge for block in piles(r) for edge in combinations(block, 2)]


def placement(h, group1):
    # list of external addresses in physical position order
    first = list(range(9)) + [h] + sorted(group1)
    assert len(first) == len(set(first)) == 20
    return first + sorted(set(U)-set(first))


def deletions():
    blocks = piles(9)
    schedule = pairs(9)
    rows = []
    for gone in schedule:
        group1 = set(gone)
        group1.update(block[0] for block in blocks if gone[0] not in block)
        h = min(set(U)-group1)
        assigned = placement(h, group1)
        # Same placement is allowed in both worlds. Replay by actual physical masks.
        lookup = {address: physical for physical, address in enumerate(assigned)}
        hits = [[], []]
        for edge in schedule:
            cut = tuple(lookup[p] for p in (1, 2, *edge))
            for shift in (0, 1):
                if not (list(masks(shift, cut))[-1][0] & 1):
                    hits[shift].append(edge)
        rows.append(dict(removed=gone, hole=h, group1=sorted(group1), hits=hits))
    return rows


def run():
    return dict(worlds=[enumerate_tests(s) for s in (0, 1)], removals=deletions())


if __name__ == '__main__':
    print(json.dumps(run(), sort_keys=True, separators=(',', ':')))
