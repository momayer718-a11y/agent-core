"""Exact prefix audit. Only observe() makes decisions."""
from itertools import combinations, product
from collections import Counter

pairs = list(combinations(range(4), 2))
line = [(0, 1), (1, 2), (2, 3)]
requests = (0, 1, 2, 3, 0)
events = [(6, 0)] + list(product(range(1, 6), range(1, 7)))
owner = [tuple(range(4))]
for i, j in pairs:
    row = list(range(4))
    row[i], row[j] = j, i
    owner.append(tuple(row))
lamps = [[sum(((x >> i) & 1) << p[i] for i in range(4))
          for x in range(16)] for p in owner]
current = [[k if s <= t else 0 for s, k in events] for t in range(6)]
due = [next((t for t, q in enumerate(requests, 1)
             if t >= s and owner[k][q] != q), 0) for s, k in events]


def observe(t, votes):
    possible = [k for k, n in enumerate(votes) if n]
    chart = max(possible, key=votes.__getitem__)
    exact = len(possible) == 1
    unique = []
    for q in range(4):
        a = owner[chart][q]
        unique.append(a if all(owner[k][q] == a for k in possible) else None)
    q = requests[t-1]
    weights = [0]*4
    for k in possible:
        weights[owner[k][q]] += votes[k]
    best = max(range(4), key=lambda i: (weights[i], i == q, -i))
    safe = q if unique[q] is None else unique[q]
    return not votes[0], exact, unique, chart, (q, safe, best), sum(votes)-weights[best]


def run(edges):
    masks = [2**a + 2**b for a, b in edges]
    # Inverse test on every possible adjacent pair of readings.
    valid = {}
    for t, x, y in product(range(1, 6), range(16), range(16)):
        valid[t,x,y] = sum(1 << e for e in range(31)
            if lamps[current[t-1][e]][x] ^ lamps[current[t][e]][y] in masks)
    out = Counter()
    bins = [[0]*5 for _ in range(3)]
    examples = {}
    names = ('old','safe','best')

    def walk(hist, active, bits, records):
        t = len(hist)
        groups = {}
        # Forward simulator carries physical state independently per event.
        for e, x in active:
            k = current[t][e]
            for m in masks:
                z = x ^ m
                y = z
                if k:
                    a, b = pairs[k-1]
                    if (z >> a ^ z >> b) & 1:
                        y ^= (1 << a) | (1 << b)
                groups.setdefault(y, []).append((e,z))
        for y, group in groups.items():
            left = bits & valid[t,hist[-1],y]
            assert left.bit_count() == len(group) and all(left >> e & 1 for e,_ in group)
            votes = [0]*7
            while left:
                bit = left & -left
                votes[current[t][bit.bit_length()-1]] += 1
                left -= bit
            decision = observe(t, votes)
            out['prefixes'] += 1
            out['lower'] += decision[-1]*len(edges)**(5-t)
            h = hist + (y,)
            r = records + (decision,)
            if t < 5:
                walk(h, group, bits & valid[t,hist[-1],y], r)
                continue
            out['histories'] += 1
            alarm, exact, _, chart, _, _ = decision
            if sum(n>0 for n in votes)>1 and alarm:
                examples.setdefault('ambiguous', (h, votes))
            if votes[0] and sum(votes)>votes[0]:
                examples.setdefault('hidden', (h, votes))
            for e,_ in group:
                s,k = events[e]
                d = due[e]
                out['worlds'] += 1
                if k:
                    out['changed'] += 1
                    out['end_alarm'] += alarm
                    out['end_exact'] += exact
                    out['end_wrong_chart'] += chart != k
                    out['due'] += bool(d)
                    if d:
                        c = r[d-1][3]
                        out['due_wrong_chart'] += c != k
                        out['due_wrong_new'] += c != k and c != 0
                        out['due_wrong_recipe'] += r[d-1][4][2] != owner[k][requests[d-1]]
                        if c != k and c:
                            examples.setdefault('wrong', (h,e,d,c))
                    for j in range(3):
                        b = 4
                        if d:
                            b = 3
                            for u in range(s-1,5):
                                if (r[u][j] if j<2 else r[u][2][requests[d-1]] is not None):
                                    b = (u+1>=d)+(u+1>d)
                                    break
                            if j == 1:
                                examples.setdefault('chart'+str(b),(h,e,d,u+1 if b!=3 else 0))
                        bins[j][b] += 1
                errs = [0]*3
                for u,(alert,known,un,ch,acts,_) in enumerate(r):
                    actual = current[u+1][e]
                    q = requests[u]
                    target = owner[actual][q]
                    assert not alert or actual
                    assert not known or ch == actual
                    assert un[q] is None or un[q] == target
                    for i in range(3):
                        errs[i] += acts[i] != target
                for i,n in enumerate(names):
                    out[n+'_errors'] += errs[i]
                    out[n+'_cases'] += bool(errs[i])
                    if not k:
                        out[n+'_unchanged_errors'] += errs[i]
    for x in range(16):
        walk((x,), [(e,x) for e in range(31)], (1<<31)-1, ())
    assert out['worlds'] == 16*len(edges)**5*31
    assert out['changed'] == 16*len(edges)**5*30
    assert all(sum(row)==out['changed'] for row in bins)
    assert out['old_cases']==out['due'] and out['best_errors']==out['lower']
    return dict(sorted(out.items())), bins, examples


if __name__ == '__main__':
    print(run(line))
