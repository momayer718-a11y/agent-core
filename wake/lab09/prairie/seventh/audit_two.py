"""Independent second test using unordered edge sets and a local view per tick."""
from collections import Counter
from itertools import combinations, product
from audit_first import all_pairs, blocks, connect, neighbors


def one(m, weave, bits):
    paths = [[], []]
    logs = [[u] for u in bits]
    for i in range(9):
        for a, rec in enumerate(logs):
            rec.append(tuple((x, y) for x, y in m if x//4 == y//4 == a))
        if i == 8:
            break
        side = int(weave[i] == 'R')
        if not paths[side]:
            base = 4*side
            p = [base, base+1+bits[side], base+2-bits[side], base+3]
            x, y, z, t = p
            paths[side] = [(x, y)]
            if (x, y) in m:
                paths[side] += [(x, z), (y, t), (z, t)]
            else:
                paths[side] += [(z, t), (x, z), (y, t)]
        e = paths[side].pop(0)
        logs[side].append((e, e in m))
        m = connect(m, e)
    return m, tuple(map(tuple, logs))


def verify(data):
    boards = list(all_pairs(set(range(8))))
    ids, _ = blocks(8, boards)
    hidden = {m: [] for m in boards}
    support = {m: set() for m in boards}
    bits = list(product(range(2), repeat=2))
    start = [((0, 4), (1, 5), (2, 6), (3, 7)), ((0, 4), (1, 6), (2, 5), (3, 7))]
    for j, left in enumerate(combinations(range(8), 4)):
        w = ''.join('L' if i in left else 'R' for i in range(8))
        for m in boards:
            items = [one(m, w, b) for b in bits]
            for a in range(2):
                hidden[m].append(Counter(t[a] for _, t in items))
            support[m].update(ids[q] for q, _ in items)
            if m in start:
                k = start.index(m)
                for c, (out, logs) in enumerate(items):
                    row = data['details'][k][4*j+c]
                    assert row[0] == w and tuple(row[1]) == bits[c]
                    assert row[3] == ids[out] and tuple(map(tuple, row[-1])) == out
                    assert row[4] == sum(y-x == 2 for x, y in out)
                    assert (row[4] == 2) == (k == 0)
                    for side, log in enumerate(logs):
                        obs = []
                        for val in row[6][side]:
                            if isinstance(val, int):
                                obs.append(val)
                            elif len(val) == 4:
                                obs.append(tuple((4*side+i, 4*side+h) for i, h in enumerate(val) if h > i))
                            else:
                                obs.append((tuple(val[0]), bool(val[1])))
                        assert tuple(obs) == log
    counts = Counter()
    for m in boards:
        for q in neighbors(m):
            if m < q:
                counts[hidden[m] == hidden[q], support[m].isdisjoint(support[q])] += 1
    obs = data['census']
    assert counts[True, True] == obs['both'] == 1
    assert counts[True, False]+1 == obs['local_equal']
    assert counts[False, True]+1 == obs['no_shared_shape']
    assert sum(counts.values()) == obs['total'] == 630
    assert hidden[start[0]] == hidden[start[1]]
    assert support[start[0]].isdisjoint(support[start[1]])
    assert data['frozen'] == [[0, 1, 1120]] and data['product_equal']
