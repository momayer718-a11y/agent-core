"""Item 5. One proposal stream, different sampling times."""
from collections import Counter
from fractions import Fraction
from itertools import combinations, product
from math import factorial
from time import process_time
import json
import sys
from turn import ALT, ID, PERMS, compose, kind, parity, wiring, word
from wiring import play, through

TIMES = (0, 1, 2, 6, 36, 128)


def advance(v, matrix):
    return [sum(x*y for x, y in zip(v, row)) for row in matrix]


def clocks():
    # Counts per destination. Accepted contacts: two orientations give
    # each unordered transposition. At the proposal clock add seven stays.
    reps = {kind(p): p for p in PERMS}
    labels = sorted(reps)
    index = {k: i for i, k in enumerate(labels)}
    joint = Counter((index[kind(q)], index[kind(compose(ALT, q))]) for q in PERMS)
    x = index[kind(ID)]
    matrix = []
    for k in labels:
        p = reps[k]
        row = Counter()
        for i, j in combinations(range(7), 2):
            r = list(p)
            r[i], r[j] = p[j], p[i]
            row[index[kind(r)]] += 1
        assert sum(row.values()) == 21
        matrix.append([row[i] for i in range(len(labels))])
    success = raw = [int(i == x) for i in range(len(labels))]

    def score(v, d):
        assert sum(v[i]*c for (i, j), c in joint.items()) == d
        variation = sum(c*max(0, v[i]-v[j]) for (i, j), c in joint.items())
        return Fraction(d+variation, 2*d)

    history = []
    for t in range(max(TIMES)+1):
        u, r = advance(success, matrix), advance(raw, matrix)
        if t in TIMES:
            known = score(success, 21**t)
            blurred = score([21*a+b for a, b in zip(success, u)], 2*21**(t+1))
            physical = score(raw, 49**t)
            different = Fraction(45, 49)**t
            assert known == 1 and 2*physical-1 <= different
            history.append(dict(t=t, action=str(known), uncertain=str(blurred),
                                proposal=str(physical), distinct_proposal=str(different)))
        success = u
        raw = [7*a+2*b for a, b in zip(raw, r)]
    return dict(types=labels, matrix=matrix, joint=[[*k, v] for k, v in sorted(joint.items())],
                series=history)


def moves(counts):
    # Type 0: both ends already connected within the diagram.
    # Types 1..4: both through, plus mask of untouched black (2), white (1).
    out = Counter()
    n = sum(counts)
    for i, j in product(range(5), repeat=2):
        ways = counts[i]*(counts[j]-(i == j))
        if not ways:
            continue
        rem = list(counts)
        rem[i] -= 1
        rem[j] -= 1
        # i supplies black, j supplies white. The new pair is internal.
        rem[0] += 1
        old_w = ((i-1) & 1) if i else 0
        old_b = ((j-1) & 2) if j else 0
        rem[1+old_b+old_w if i or j else 0] += 1
        out[tuple(rem)] += ways
    h = n-counts[0]
    assert sum(out.values()) == n*(n-1)
    assert all(v[0]-counts[0] in (0, 1) for v in out)
    assert sum(w for v, w in out.items() if v[0] > counts[0]) == h*(h-1)
    return out


def distribution(n, times):
    cache = {}
    now = {(0, 0, 0, 0, n): 1}
    rows = []
    D = n*(n-1)
    for t in range(max(times)+1):
        if t in times:
            hist = Counter()
            for state, w in now.items():
                h = n-state[0]
                old = state[2]+state[3]+2*state[4]
                hist[h, old] += w
            den = D**t
            assert sum(hist.values()) == den
            gone = sum(v for (h, m), v in hist.items() if not m)
            fixed = sum(v for (h, m), v in hist.items() if h == 1)
            rows.append(dict(t=t, den=den, gone=gone, fixed=fixed, both=hist[1, 0],
                             hist=[[*k, v] for k, v in sorted(hist.items())]))
        if t == max(times):
            break
        new = Counter()
        for state, w in now.items():
            if state not in cache:
                cache[state] = moves(state)
            for z, m in cache[state].items():
                new[z] += w*m
        now = new
    mean = sum(Fraction(D, h*(h-1)) for h in range(2, n+1))
    assert mean == (n-1)**2
    return dict(n=n, mean=int(mean), rows=rows)


def small(n, depth):
    # Enumerate every accepted sequence from every bipartite start.
    # Simultaneously replay it on *all* pairings, including nonbipartite.
    from itertools import permutations
    from wiring import close, pairings
    boards = list(pairings(2*n))
    probes = list(product(range(n), repeat=2))
    table = [{(i, j): close(b, 2*i, 2*j+1) for i, j in probes} for b in boards]
    names = {b: i for i, b in enumerate(boards)}
    laws = [Counter() for _ in range(depth+1)]
    counts = [1]
    for i in range(1, n+1):
        counts.append(counts[-1]*(2*i-1))

    def visit(p, outcomes, old, t):
        h = counts.index(len(outcomes), 1)
        laws[t][h, len(old)] += 1
        if t == depth:
            return
        for i, j in probes:
            if p[i] != j:
                y = {names[table[a][i, j]] for a in outcomes}
                visit(word(p, [(i, j)]), y, old-{2*i, 2*j+1}, t+1)
    for p in permutations(range(n)):
        visit(p, set(range(len(boards))), set(range(2*n)), 0)
    d = distribution(n, range(depth+1))
    for z, row in zip(laws, d['rows']):
        assert z == {(h, m): factorial(n)*v for h, m, v in row['hist']}
    return dict(n=n, total=[sum(z.values()) for z in laws],
                hist=[[[*k, v] for k, v in sorted(z.items())] for z in laws])


def example():
    attempts = [(0, 0)] + [(i, i+1) for i in range(6)] + [(6, 1), (1, 0)]
    records, snapshots = [], []
    for p in (ID, ALT):
        events, old, seq = [], set(range(14)), []
        for t, (i, j) in enumerate(attempts, 1):
            change = p[i] != j
            if change:
                p = word(p, [(i, j)])
                seq.append((2*i, 2*j+1))
                old.difference_update(seq[-1])
            d = through(14, seq)
            events.append([t, (i, j), int(change), len(seq), p, parity(p), d, sorted(old)])
            if len(seq) == 8:
                assert not old and d == 2
                assert play(wiring(ID), seq) == play(wiring(ALT), seq) == wiring(p)
                snapshots.append([t, p])
        records.append(events)
    assert all(a[4] == b[4] for a, b in zip(*records))
    assert len(snapshots) == 2 and snapshots[0][1] != snapshots[1][1]
    return dict(stream=attempts, records=records, eighth=snapshots)


def run():
    counts = Counter()
    for i, j in product(range(7), repeat=2):
        x, y = (word(p, [(i, j)]) for p in (ID, ALT))
        size = sum(a != b for a, b in zip(x, y))
        counts[size] += 1
    assert counts == {0: 4, 2: 45}
    return dict(boards=len(PERMS), pairs=len(PERMS)*21//2, meeting=sorted(counts.items()),
                clocks=clocks(), replay=distribution(7, TIMES),
                small=[small(2, 6), small(3, 5)], example=example())


if __name__ == '__main__':
    start = process_time()
    print(json.dumps(run(), separators=(',', ':')))
    print('CPU', process_time()-start, file=sys.stderr)
