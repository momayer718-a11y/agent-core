"""Item 2. A complete local record, a whole-board reader and a product control."""
from collections import Counter
from itertools import combinations, product
from time import process_time
import json
import sys
from wiring import close, edges, pairings, play, shapes, switches, through, trace

COINS = list(product(range(2), repeat=2))
WEAVES = [''.join('L' if i in places else 'R' for i in range(8))
          for places in combinations(range(8), 4)]
F = ((0, 1), (0, 2))
G = ((2, 3), (1, 3))
START = ((4, 5, 6, 7, 0, 1, 2, 3), (4, 6, 5, 7, 0, 2, 1, 3))


def choose(site, coin, hit):
    u, v = coin, 1-coin
    raw = (F[u], F[v], G[v], G[u]) if hit else (F[u], G[u], F[v], G[v])
    return tuple((4*site+x, 4*site+y) for x, y in raw)


def merge(w, seqs):
    seq = [iter(s) for s in seqs]
    return tuple(next(seq[a == 'R']) for a in w)


def internal(p, a):
    off = 4*a
    return tuple(v-off if off <= v < off+4 else -1 for v in p[off:off+4])


def act(p, w, coins):
    plans = [None, None]
    tracks = [[coins[a], internal(p, a)] for a in range(2)]
    idx = [0, 0]
    for ch in w:
        a = int(ch == 'R')
        if not idx[a]:
            f = 4*a+1+coins[a]
            plans[a] = choose(a, coins[a], p[4*a] == f)
        e = plans[a][idx[a]]
        x, y = e
        tracks[a].append((e, int(p[x] == y)))
        idx[a] += 1
        p = close(p, x, y)
        for b in range(2):
            tracks[b].append(internal(p, b))
    return p, tuple(plans), tuple(tuple(z) for z in tracks)


def twos(p):
    return sum(min(b-a, 8+a-b) == 2 for a, b in edges(p))


def frozen(boards):
    check = []
    result = {}
    for w in WEAVES:
        for u, x, v, y in product(range(2), repeat=4):
            orders = (choose(0, u, x), choose(1, v, y))
            seq = merge(w, orders)
            assert len(set(seq)) == 8 and len({i for e in seq for i in e}) == 8
            outcomes = {play(p, seq) for p in boards}
            rank = through(8, seq)
            check.append((rank, len(outcomes)))
            assert rank == 0 and len(outcomes) == 1
            result[w, orders] = outcomes.pop()
    return result, [[*k, v] for k, v in sorted(Counter(check).items())]


def survey(m, ids, replay):
    local = [[], []]
    shapes_seen = set()
    joints, independent = [], []
    rows = []
    for w in WEAVES:
        runs = [act(m, w, uv) for uv in COINS]
        for b in range(2):
            local[b].append(tuple(sorted(t[b] for q, s, t in runs)))
        freq = Counter(q for q, s, t in runs)
        joints.append(sorted(freq.items()))
        law = Counter(replay[w, (a[1][0], b[1][1])] for a, b in product(runs, repeat=2))
        independent.append(sorted(law.items()))
        for uv, (q, s, t) in zip(COINS, runs, strict=True):
            shapes_seen.add(ids[q])
            assert replay[w, s] == q
            if m in START:
                j = '#'.join(str(int(s[b] == choose(b, uv[b], True))) for b in range(2))
                rows.append([w, uv, j, ids[q], twos(q), s, t, edges(q)])
    return local, shapes_seen, joints, independent, rows


def run():
    boards = list(pairings(8))
    ids, groups = shapes(boards)
    replay, checks = frozen(boards)
    table = {p: survey(p, ids, replay) for p in boards}
    census, passes = Counter(), []
    for p in boards:
        left, shapes_p, jp, cp, _ = table[p]
        for q in switches(p):
            right, shapes_q, jq, cq, _ = table[q]
            hidden = left == right
            clear = not (shapes_p & shapes_q)
            census['total'] += 1
            census['local_equal'] += hidden
            census['no_shared_shape'] += clear
            census['joint_laws_differ'] += jp != jq
            census['no_product_signal'] += cp == cq
            if hidden and clear:
                census['both'] += 1
                census['both_plus_product'] += cp == cq
                passes.append([edges(p), edges(q), sorted(shapes_p), sorted(shapes_q)])
    assert census['total'] == 630
    data = [table[m] for m in START]
    details = [d[4] for d in data]
    example = []
    for m, d in zip(START, data):
        seq = merge(WEAVES[0], act(m, WEAVES[0], (0, 0))[1])
        example.append(dict(start=edges(m), weave=WEAVES[0], coins=[0, 0], trace=trace(m, seq),
                            joint=[[edges(q), w] for q, w in d[2][0]],
                            product=[[edges(q), w] for q, w in d[3][0]]))
    return dict(census=census, passes=passes, frozen=checks,
                shapes=[edges(t[0]) for t in groups], examples=example,
                local_equal=[data[0][0][b] == data[1][0][b] for b in range(2)],
                product_equal=data[0][3] == data[1][3],
                hist=[sorted(Counter(row[4] for row in part).items()) for part in details],
                details=details)


if __name__ == '__main__':
    start = process_time()
    print(json.dumps(run(), separators=(',', ':')))
    print('CPU', process_time()-start, file=sys.stderr)
