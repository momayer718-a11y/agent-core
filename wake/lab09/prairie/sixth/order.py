"""Every switch of a twelve-terminal board. Exact schedule weights."""
from collections import Counter, defaultdict
from itertools import product, permutations
from time import process_time
import json
from circle import classes, length, orbit
from splice import join, matchings, ordered, switches

N = 12
ORD = list(permutations(range(3)))
LAWS = {'together': [4, 0, 0, 2], 'apart': [0, 2, 2, 1],
        'independent': [1, 1, 1, 1]}


def schedules():
    records = []
    for a, b in product(ORD, repeat=2):
        cuts = [(u, u+1) for i, j in zip(a, b) for u in (i, j+6)] + [(4, 5), (10, 11)]
        # 0..11 are output slots. 12..23 denote distinct open input sockets.
        boundary = tuple((u, u+N) for u in range(N))
        for c in cuts:
            boundary = join(boundary, c)
        paths = [(x-N, y) for y, x in boundary if y < N <= x]
        cat = 2*(a[1] != 1) + (b[1] != 1)
        predicted = 2*(int(a[1]==1) + int(b[1]==1))
        assert len(paths) == predicted
        assert sum(y < 4 for _, y in paths) == 2*(a[1]==1)
        records.append(dict(left=a, right=b, cuts=cuts, category=cat,
                            through=paths, wiring=boundary))
    # Raw weights per schedule: together (4,0,0,2) would total 48,
    # so normalize the 4 good and 16 bad orders as 2,1 out of 24.
    for name, weights in LAWS.items():
        mass = [weights[r['category']] for r in records]
        for side in ('left', 'right'):
            for a in ORD:
                assert 6*sum(w for r, w in zip(records, mass) if r[side]==a) == sum(mass)
    return records


def play(m, cuts):
    for c in cuts:
        m = join(m, c)
    return m


def transform(m, s, r):
    return ordered(((s*u+r) % N, (s*v+r) % N) for u, v in m)


def top(boards, ix, blocks, good):
    # Store exact outcomes, not just their separate shapes, for paired comparisons.
    image = {b: tuple(play(b, g['cuts']) for g in good) for b in boards}
    shapes = sorted({ix[p] for z in image.values() for p in z})
    ids = {p: j for j, p in enumerate(shapes)}
    weights = []
    for b in blocks:
        w = Counter(ids[ix[p]] for m in b for p in image[m])
        weights.append([w[j]*(24//len(b)) for j in range(len(shapes))])
    return image, shapes, weights


def tests(blocks, shapes, k):
    from itertools import combinations
    samples = sorted({min(orbit(e, N)) for i in shapes for e in combinations(blocks[i][0], k)})
    inc = [[(24//len(blocks[i])) * sum(all(x in b for x in e) for b in blocks[i])
            for i in shapes] for e in samples]
    return samples, inc


def probe(q, d):
    options, matrix = q
    v = [sum(x*y for x, y in zip(row, d)) for row in matrix]
    j = max(range(len(v)), key=lambda i: abs(v[i]))
    return abs(v[j]), [options[j], v[j]]


def run():
    sched = schedules()
    good = [g for g in sched if g['category']==0]
    boards = list(matchings(range(N)))
    ix, blocks = classes(boards, N)
    image, shapes, weights = top(boards, ix, blocks, good)
    queries = [tests(blocks, shapes, k) for k in (1, 2)]
    names = {b: i for i, b in enumerate(boards)}
    # Enumerate all 24 input orientations with multiplicity for each board.
    signatures = [tuple(names[y] for s in [1, -1] for r in range(12)
                        for y in image[transform(m, s, r)]) for m in boards]
    freq, proof = defaultdict(Counter), {}
    for i, m in enumerate(boards):
        for p in switches(m):
            a, b = ix[m], ix[p]
            h = sum(u!=v for u, v in zip(signatures[i], signatures[names[p]]))
            key = min(a, b), max(a, b)
            freq[key][h] += 1
            proof.setdefault((key, h), (m, p) if a <= b else (p, m))
    counts = defaultdict(Counter)
    hist = Counter()
    best = {}
    lines = []
    for key, hs in sorted(freq.items()):
        a, b = key
        kind = 'same' if a==b else 'hidden' if length(blocks[a][0])==length(blocks[b][0]) else 'plain'
        d = [u-v for u, v in zip(weights[a], weights[b])]
        tv = sum(x for x in d if x > 0)
        (one, e), (two, f) = [probe(q, d) for q in queries]
        lines.append([a, b, kind, tv, one, two, sorted(hs.items())])
        assert one <= tv*24 and two <= tv*24 and tv <= min(hs)
        for h, w in sorted(hs.items()):
            hist[tv] += w
            ct = counts[kind]
            ct['pairs'] += w
            flags = dict(S=h>0, V=tv>0, B1=one>0, B2=two>0, gap=h>0 and tv==0,
                         quarter=tv>=72, equal=h==tv>0)
            for k, yes in flags.items():
                if yes:
                    ct[k] += w
            for label, score in [('best', tv), ('hidden_single', one if kind=='hidden' else -1),
                                 ('gap', h if flags['gap'] and kind!='same' else -1),
                                 ('lost', h-tv), ('blind', 1 if kind!='same' and h==0 else -1)]:
                if score > best.get(label, {}).get('score', -1):
                    best[label] = dict(score=score, boards=proof[key, h], index=key,
                                       first=weights[a], second=weights[b], S=h, V=tv,
                                       test1=e, test2=f)
    assert sum(hist.values()) == 155925 and len(good)==4
    return dict(schedules=sched, laws=LAWS, inputs=[b[0] for b in blocks],
                output_indices=shapes, weights=weights, counts=counts, hist=hist,
                examples=best, records=lines)


if __name__ == '__main__':
    start = process_time()
    print(json.dumps(run(), separators=(',', ':')))
    print('CPU', process_time()-start, file=__import__('sys').stderr)
