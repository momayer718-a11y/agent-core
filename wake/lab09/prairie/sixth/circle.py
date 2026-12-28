"""Exact readout probabilities for a disc with no distinguished diameter."""
from collections import Counter, defaultdict
from itertools import combinations
from math import comb
from time import process_time
from splice import T, covered, first, join, matchings, ordered, switches
import json


def perm(m):
    p = [0] * (2*len(m))
    for a, b in m:
        p[a], p[b] = b, a
    return p


def rings(a, b):
    # Half lengths of alternating cycles, including common edges.
    n = len(a)
    used = 0
    ans = []
    for i in range(n):
        if not used >> i & 1:
            l = 0
            j = i
            while True:
                used |= (1 << j) | (1 << a[j])
                j = b[a[j]]
                l += 1
                if j == i:
                    break
            ans.append(str(l))
    return ''.join(sorted(ans))


def kernel(n, boards, t=T):
    # Exclude x whole edges and y additional single tips of the initial board.
    d = n//2
    base = perm(boards[0])
    labels = [rings(base, perm(b)) for b in boards]
    volume = Counter(labels)
    idx = {m: i for i, m in enumerate(boards)}
    pairs = list(combinations(range(n), 2))
    nbr = [[idx[join(m, uv)] for uv in pairs] for m in boards]
    mass = Counter()
    free = {}
    for x in range(d+1):
        for y in range(d-x+1):
            avoid = set(range(2*x)) | set(range(2*x, 2*(x+y), 2))
            if len(avoid) > n-2:
                continue
            mult = (-1)**y * comb(d, x)*comb(d-x, y)*2**y
            legal = [j for j, (u, v) in enumerate(pairs) if u not in avoid and v not in avoid]
            active = {0: 1}
            for _ in range(t):
                nxt = defaultdict(int)
                for i, val in active.items():
                    row = nbr[i]
                    for j in legal:
                        nxt[row[j]] += val
                active = nxt
            assert sum(active.values()) == len(legal)**t
            for i, val in active.items():
                mass[labels[i]] += val * mult
            if x+y == 0:
                free = {k: mass[k]//v for k, v in volume.items()}
                assert all(active.get(i, 0) == free[k] for i, k in enumerate(labels))
    assert all(v >= 0 and v % volume[k] == 0 for k, v in mass.items())
    assert sum(mass.values()) == covered(n, n, t)
    return dict(volume=volume, every=free, gone={k: mass[k]//v for k, v in volume.items()})


def orbit(m, n):
    return {ordered(((s*u+r) % n, (s*v+r) % n) for u, v in m)
            for s in (-1, 1) for r in range(n)}


def length(m):
    n = 2*len(m)
    return sorted(min(y-x, n+x-y) for x, y in m)


def classes(boards, n):
    ix, blocks = {}, []
    for b in boards:
        if b not in ix:
            members = sorted(orbit(b, n))
            ix.update((p, len(blocks)) for p in members)
            blocks.append(members)
    return ix, blocks


def probes(blocks, n, k):
    # Return a sparse incidence table for named k-wire queries. Scale by 2n.
    prototypes = sorted({min(orbit(part, n)) for b in blocks
                         for part in combinations(b[0], k)})
    section = {p: j for j, p in enumerate(prototypes)}
    matrix = []
    for b in blocks:
        freq = Counter(section[p] for m in b for p in combinations(m, k) if p in section)
        matrix.append([(j, a*(2*n//len(b))) for j, a in sorted(freq.items())])
    return prototypes, matrix


def probabilities(boards, n, blocks, weights):
    p = [perm(m) for m in boards]
    index = {m: i for i, m in enumerate(boards)}
    masks = [[index[m] for m in block] for block in blocks]
    full, gone = [], []
    for group in masks:
        source = p[group[0]]
        row = [rings(source, dest) for dest in p]
        for which, table in [('every', full), ('gone', gone)]:
            w = weights[which]
            table.append([sum(w[row[i]] for i in ids) for ids in masks])
    assert all(sum(row) == comb(n, 2)**T for row in full)
    assert all(sum(row) == covered(n, n, T) for row in gone)
    return full, gone


def answer(row, info):
    keys, incidence = info
    out = [0]*len(keys)
    for mass, entry in zip(row, incidence, strict=True):
        for j, w in entry:
            out[j] += w*mass
    return out


def diff(a, b):
    return [x-y for x, y in zip(a, b, strict=True)]


def value(a):
    return max(map(abs, a), default=0)


def measures(rows, tests):
    return [(r, *(answer(r, probe) for probe in tests)) for r in rows]


def summary(n, boards, blocks, ix, tables, tests):
    grouped = Counter(tuple(sorted([ix[m], ix[p]])) for m in boards for p in switches(m))
    assert sum(grouped.values()) == len(boards)*comb(n//2, 2)
    # Zero-time after random rotation or reflection.
    zero = [[int(i == j) for j in range(len(blocks))] for i in range(len(blocks))]
    table = [measures(t, tests) for t in (zero, *tables)]
    scale = [1, comb(n, 2)**T, covered(n, n, T)]
    counts = defaultdict(Counter)
    records, examples = [], {}
    for (i, j), w in sorted(grouped.items()):
        a, b = blocks[i][0], blocks[j][0]
        kind = 'same' if i == j else 'hidden' if length(a)==length(b) else 'plain'
        cnt = counts[kind]
        cnt['pairs'] += w
        cnt['classes'] += 1
        stats, delta = [], []
        for tag, tab in zip(('start', 'every', 'gone'), table, strict=True):
            d, x, y = (diff(v, z) for v, z in zip(tab[i], tab[j], strict=True))
            tv = sum(e for e in d if e > 0)
            delta.append(d)
            stats.extend((tv, value(x), value(y)))
            for test, flag in [('V', tv > 0), ('B1', value(x)>0), ('B2', value(y)>0),
                               ('half', tv > 0 and value(y) >= n*tv)]:
                if flag:
                    cnt[tag+'_'+test] += w
        # Twice the signed transfer advantage. Equal priors and fair ties.
        tr = sum((int(a1>0)-int(a1<0))*a2 for a1, a2 in zip(delta[1], delta[2]))
        ratio = stats[6]*scale[1] - stats[3]*scale[2]
        cnt['up' if ratio>0 else 'down' if ratio<0 else 'flat'] += w
        cnt['negative' if tr<0 else 'positive' if tr>0 else 'neutral'] += w
        records.append([i, j, w, kind, *stats, tr])
        if kind != 'same' and kind not in examples:
            aa, bb = next((m, p) for m in blocks[i] for p in blocks[j]
                          if len(set(m)^set(p)) == 4)
            last = table[-1]
            ex = dict(indices=[i, j], boards=[aa, bb], lengths=[length(a), length(b)])
            for k in (1, 2):
                q = diff(last[i][k], last[j][k])
                u = max(range(len(q)), key=lambda z: abs(q[z]))
                ex['test'+str(k)] = [tests[k-1][0][u], last[i][k][u], last[j][k][u]]
            ex['shape_masses'] = [last[i][0], last[j][0]]
            examples[kind] = ex
    return dict(denominators=scale, counts=counts, examples=examples, records=records)


def run(n):
    boards = list(matchings(range(n)))
    ix, blocks = classes(boards, n)
    weights = kernel(n, boards)
    tables = probabilities(boards, n, blocks, weights)
    tests = [probes(blocks, n, k) for k in (1, 2)]
    return dict(n=n, kernel=weights, shapes=[b[0] for b in blocks],
                probes=[len(z[0]) for z in tests],
                **summary(n, boards, blocks, ix, tables, tests))


if __name__ == '__main__':
    start = process_time()
    data = run(10)
    print(json.dumps(data, separators=(',', ':')))
    print('CPU', process_time() - start, file=__import__('sys').stderr)
