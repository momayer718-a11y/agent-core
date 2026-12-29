"""Item 1. Exact twelve-port experiment in PLAN."""
from array import array
from collections import Counter
from fractions import Fraction
from itertools import permutations, product
from time import process_time
import json
import sys
from wiring import (accuracy, close, compare, edges, law, overlay, pairings,
                    play, shapes, switches, tables, through, trace, tvnum)

N = 12
ORD = tuple(permutations(range(3)))
ACTIONS = list(product(ORD, repeat=2))
TAPES = list(product(range(6), range(6)))
DEN = len(TAPES)*3


def cuts(l, r):
    return [(j, j+1) for x, y in zip(l, r) for j in (x, y+6)] + [(4, 5), (10, 11)]


def order(u, seen):
    i = u//2
    if i == 1:
        j = 2*(u % 2)
    else:
        j = 1 if seen else 2-i
    return (i, j, 3-i-j)


def decode(p):
    left = [order(u, p[u//2] == u//2+1) for u in range(6)]
    right = []
    for i in range(3):
        q = close(p, i, i+1)
        right.append([order(v, q[6+v//2] == 7+v//2) for v in range(6)])
    joint = [(left[u], right[u//2][v]) for u, v in TAPES]
    separate = [(left[u], right[k][v]) for u, v in TAPES for k in range(3)]
    a = Counter(x for x, y in joint)
    b = Counter(y for x, y in joint)
    freq = Counter(separate)
    assert all(a[x]*b[y] == 12*freq[x, y] for x, y in ACTIONS)
    return joint, separate


def catalog(boards):
    names = {p: j for j, p in enumerate(boards)}
    seqs = {a: cuts(*a) for a in ACTIONS}
    rank = {a: through(N, s) for a, s in seqs.items()}
    fixed = {a: set() for a in ACTIONS}
    mass = [Counter(), Counter()]
    local, ctrl, ranks = [], [], []
    dep = 0
    for p in boards:
        orders = decode(p)
        active = {a for arr in orders for a in arr}
        images = {}
        for a, s in seqs.items():
            q = play(p, s)
            fixed[a].add(q)
            if a in active:
                images[a] = names[q], overlay(p, q)
        for r, arr in enumerate(orders):
            for a, ct in Counter(arr).items():
                mass[r][images[a][1]] += ct*(3 if r == 0 else 1)
        local.append(array('H', (images[a][0] for a in orders[0])))
        ctrl.append(array('H', (images[a][0] for a in orders[1])))
        ranks.append(bytes(rank[a] for a in orders[0]))
        dep += Counter(orders[0]*3) != Counter(orders[1])
    sizes = [[l, r, rank[l, r], len(fixed[l, r])] for l, r in ACTIONS]
    assert all(len(fixed[a]) == (1 if rank[a] < 4 else 3) for a in ACTIONS)
    return local, ctrl, ranks, sizes, dep, [law(boards, m, DEN) for m in mass]


def enumerate_pairs(boards, ids, local, ctrl, ranks):
    groups, examples, cross = Counter(), {}, Counter()
    index = {p: i for i, p in enumerate(boards)}
    ctrl_diff = 0
    witness = {}
    for i, p in enumerate(boards):
        for q in switches(p):
            j = index[q]
            key = tuple(sorted((ids[p], ids[q])))
            groups[key] += 1
            examples.setdefault(key, [edges(b) for b in ((p, q) if ids[p] <= ids[q] else (q, p))])
            ctrl_diff += sum(x != y for x, y in zip(ctrl[i], ctrl[j]))
            for h, (x, y, r, t) in enumerate(zip(local[i], local[j], ranks[i], ranks[j])):
                cross[min(r, t), max(r, t), x != y] += 1
                if x != y and max(r, t) < 4 and (not witness or max(r, t) < witness['max_rank']):
                    s, u = decode(p)[0][h], decode(q)[0][h]
                    witness = dict(max_rank=max(r, t), tape=TAPES[h], orders=[s, u],
                                   traces=[trace(p, cuts(*s)), trace(q, cuts(*u))],
                                   swapped=[edges(play(p, cuts(*u))), edges(play(q, cuts(*s)))])
                    assert witness['swapped'] == [edges(boards[y]), edges(boards[x])]
    assert sum(groups.values()) == 155925
    count = 155925*len(TAPES)
    assert sum(cross.values()) == count
    diff = sum(w for (a, b, flag), w in cross.items() if flag)
    short = sum(w for (a, b, flag), w in cross.items() if flag and b < 4)
    s = [Fraction(diff, count), Fraction(ctrl_diff, count*3)]
    metrics = dict(tapes=len(TAPES), control_tapes=DEN, switches=155925,
                   rank_counts=[[*k, w] for k, w in sorted(cross.items())],
                   short_diff=short, local_diff=diff, control_diff=ctrl_diff,
                   S=list(map(str, s)), example=witness)
    return groups, examples, metrics


def run():
    boards = list(pairings(N))
    ids, blocks = shapes(boards)
    local, ctrl, ranks, sizes, dep, laws = catalog(boards)
    groups, ex, paired = enumerate_pairs(boards, ids, local, ctrl, ranks)
    observed = tables(blocks, *laws)
    den = laws[0]['den']
    assert den == laws[1]['den']
    score = [0, 0]
    wins = Counter()
    records, best = [], {}
    for key, w in sorted(groups.items()):
        i, j = key
        t = [tvnum(rows[i], rows[j]) for rows in observed]
        assert all(Fraction(x, den) <= Fraction(s) for x, s in zip(t, paired['S']))
        records.append([i, j, w, *t])
        if i == j:
            assert not any(t)
            continue
        for k in (0, 1):
            score[k] += t[k]*w
        tag = compare(*t)
        wins[tag] += w
        delta = abs(t[0]-t[1])
        if tag not in best or best[tag]['gap'] < delta:
            best[tag] = dict(gap=delta, TV_num=t, indices=key, boards=ex[key],
                             positive_shapes=[[h for h, (x, y) in enumerate(zip(r[i], r[j])) if x > y]
                                              for r in observed])
    count = sum(wins.values())
    assert count == 155214
    mean = [accuracy(x, den*count) for x in score]
    return dict(laws=laws, distinct_shapes=count, shapes=len(blocks), dependent=dep,
                frozen=sizes, paired=paired, sums=score, decisions=wins, accuracy=mean,
                verdict=compare(*score), examples=best, records=records)


if __name__ == '__main__':
    start = process_time()
    print(json.dumps(run(), separators=(',', ':')))
    print('CPU', process_time()-start, file=sys.stderr)
