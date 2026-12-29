"""Verify the four exact bounds. No optimization routine or path simulator."""
from collections import Counter
from csv import DictReader
from fractions import Fraction as Q
from io import StringIO
from itertools import product
from math import perm
from pathlib import Path


def words(n):
    # Strings canonically numbered in order of first appearance.
    if n == 1:
        yield (0,)
    else:
        for x in words(n-1):
            for z in range(max(x)+2):
                yield x+(z,)


def canon(seq):
    seen = {}
    return tuple(seen.setdefault(x, len(seen)) for x in seq)


def label(word, mode):
    bins = (word[:4], word[4:6], word[6:7], word[7:]) if mode == 'labels' else (word,)
    pieces = [''.join(str(section.count(z)) for section in bins) for z in set(word)]
    return '.'.join(sorted(pieces))


def rewards():
    # After observing the first order within the earliest side, write
    # each of the other three orders as a pair of tips, coded 0..5.
    # B tips are 2,3. Indices 4,5 name their internal pairs A,B.
    ends = ({0, 2}, {0, 3}, {1, 2}, {1, 3}, {0, 1}, {2, 3})
    count = Counter()
    for j, prior in ((2, 96), (3, 48)):
        for x, y, z in product(range(6), repeat=3):
            if min(x, y, z) >= 4:
                continue
            if not {2, 3}.issubset(ends[x] | (ends[y] if j == 3 else set())):
                continue
            count[canon((6, 7, 8, 9, 4, x, y, z))] += prior
    assert sum(count.values()) == 8256
    return count


def check(cert_text, range_text):
    small = list(words(7))
    full = list(words(8))
    assert (len(small), len(full)) == (877, 4140)
    reward = rewards()
    cert = list(DictReader(StringIO(cert_text)))
    summary = list(DictReader(StringIO(range_text)))
    assert len(summary) == 4
    assert len(cert) == 2*(392+22)
    result = []
    for mode, target in product(('labels', 'positions'), ('min', 'max')):
        sign = 1 if target == 'max' else -1
        def select(r):
            return (r['symmetry'], r['goal']) == (mode, target)

        [score] = filter(select, summary)
        optimum = Q(score['event_weight'])
        assert int(score['words']) == 14**8 and Q(score['vs_iid']) == optimum/8256
        rows = {r['blocks']: r for r in filter(select, cert)}
        classes = {w: label(w, mode) for w in full}
        mult = Counter(classes.values())
        assert set(rows) == set(mult) and len(rows) == int(score['classes'])
        assert len(rows) == (392 if mode == 'labels' else 22)
        sums = Counter()
        for w in full:
            sums[classes[w]] += reward[w]
        for k, r in rows.items():
            assert mult[k] == int(r['patterns']) and sums[k] == int(r['event_words'])
            assert Q(r['weight']) >= 0 and Q(r['penalty']) >= 0
            assert Q(r['weight'])*Q(r['penalty']) == 0

        primal = {w: Q(rows[k]['weight']) for w, k in classes.items()}
        assert sum(primal[w]*perm(14, len(set(w))) for w in full) == 14**8
        assert sum(primal[w]*reward[w] for w in full) == optimum
        checked = 0
        for j, w in product(range(8), small):
            d = max(w)+1
            extend = [primal[canon(w[:j]+(i,)+w[j:])] for i in range(d+1)]
            assert sum(extend[:d])+(14-d)*extend[d] == 14
            checked += 1

        # Work directly with all 4140 patterns. Distribute the penalties
        # evenly. For a position-invariant law also spread the event counts.
        coef = {}
        for w, k in classes.items():
            val = Q(sums[k], mult[k]) if mode == 'positions' else Q(reward[w])
            coef[w] = sign*val+Q(rows[k]['penalty'])/mult[k]
        assert sum(coef.values()) == sign*optimum
        for w in sorted(full, key=lambda w: -len(set(w))):
            if not coef[w]:
                continue
            singleton = [i for i, z in enumerate(w) if w.count(z) == 1]
            if not singleton:
                continue
            i = singleton[-1]
            factor = coef.pop(w)/(15-len(set(w)))
            for other in set(w)-{w[i]}:
                merged = canon(w[:i]+(other,)+w[i+1:])
                coef[merged] -= factor
        assert not any(coef.values())
        result.append((mode, target, optimum, checked, 0))
    return result


if __name__ == '__main__':
    base = Path(__file__).resolve().parent
    print(check((base/'certificate.csv').read_text(), (base/'range.csv').read_text()))
