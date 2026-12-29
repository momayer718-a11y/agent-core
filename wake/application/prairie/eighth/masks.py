"""Full XOR survey and static obstruction test. Numbering is zero based inside."""
from itertools import combinations, permutations, product
from functools import cache
import json


def inequalities(p, c):
    # Bit i requires edge weights i and i+1 to be equal.
    bad = 0
    for i, j, k in combinations(range(len(p)), 3):
        x, y, z = p[i], p[j], p[k]
        if not (x > y > z and c[x] == c[z] != c[y]):
            continue
        before = sum((t < i and a < x) or (t < j and a < y) or (t < k and a < z)
                     for t, a in enumerate(p))
        after = sum((t > i and a > x) or (t > j and a > y) or (t > k and a > z)
                    for t, a in enumerate(p))
        for s in range(before, len(p)-2-after):
            bad |= 1 << s
    return bad


def edge_tally(p, c):
    # Canonical sort by bringing the next minimum to the left.
    q = list(p)
    w = [0]*(len(p)-1)
    for x in range(len(p)):
        for j in range(q.index(x)-1, x-1, -1):
            w[j] += c[x] != c[q[j]]
            q[j], q[j+1] = q[j+1], q[j]
    return w


def targets(p, c):
    """Returns independent group contributions, attainable bitset, required joins."""
    bad = inequalities(p, c)
    groups = [0]
    for i, value in enumerate(edge_tally(p, c)):
        groups[-1] += value
        if not (bad >> i & 1) and i+2 < len(p):
            groups.append(0)
    bits = 1
    for w in groups:
        bits |= bits << w
    return groups, bits, bad


def digits(t):
    return ''.join(map(str, t))


def strings(n):
    for t in product(range(2), repeat=n-1):
        if any(t):
            yield (0,) + t


def enumerator(c, edges):
    @cache
    def counts(p):
        union = 0
        for i, (a, b) in enumerate(zip(p, p[1:])):
            if a > b:
                q = p[:i] + (b, a) + p[i+2:]
                union |= counts(q) << (edges[i] * (c[a] ^ c[b]))
        return union or 1
    return counts


def rows():
    for n in range(2, 7):
        ps = list(permutations(range(n)))
        for c in strings(n):
            test = [targets(p, c) for p in ps]
            empirical = [1]*len(ps)
            for m in strings(n):
                e = [x ^ y for x, y in zip(m, m[1:])]
                bends = sum((a ^ b) << i for i, (a, b) in enumerate(zip(e, e[1:])))
                search = enumerator(c, e)
                vals = list(map(search, ps))
                if search.cache_info().currsize >= 2_000_000:
                    raise RuntimeError("unresolved")
                search.cache_clear()
                fixed = strong = errors = gaps = 0
                first = None
                for i, v in enumerate(vals):
                    unique = v.bit_count() == 1
                    if unique:
                        fixed += 1
                        strong += v >= 4
                        empirical[i] |= v
                    err = unique != (not (bends & test[i][2]))
                    gap = v.bit_length() - (v & -v).bit_length() != 2*(v.bit_count()-1)
                    errors += err
                    gaps += gap
                    if (err or gap) and first is None:
                        first = [digits(x+1 for x in ps[i]), v]
                yield dict(n=n, colour=digits(c), mask=digits(m), total=len(ps),
                           fixed=fixed, strong=strong, reverse=vals[-1], errors=errors,
                           parity_gaps=gaps, first=first)
            holes = [i for i, v in enumerate(empirical) if v.bit_count() < v.bit_length()]
            wrong = [i for i, v in enumerate(empirical) if v != test[i][1]]
            def example(indices):
                if not indices:
                    return None
                j = indices[0]
                return [digits(x+1 for x in ps[j]), empirical[j], test[j][0]]
            yield dict(n=n, colour=digits(c), pairs=len(ps), holes=len(holes),
                       first_hole=example(holes), misses=len(wrong), first_miss=example(wrong))


if __name__ == '__main__':
    for row in rows():
        print(json.dumps(row, separators=(',', ':')))
