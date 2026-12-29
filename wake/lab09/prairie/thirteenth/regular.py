"""Exact labelled counts, reduced by permutations within each phase."""
from collections import Counter
from functools import cache
from itertools import combinations, permutations, product
from common import bits, graph, listed, new, table


@cache
def matrices(p, d):
    rows = [sum(1 << j for j in cols) for cols in combinations(range(p), d)]
    return sorted(sum(x << (i*p) for i, x in enumerate(m))
                  for m in product(rows, repeat=p)
                  if all(sum((x >> j) & 1 for x in m) == d for j in range(p)))


def transform(p, value, u, v):
    return sum(1 << (u[k//p]*p+v[k % p]) for k in bits(value))


def quotient(p, d):
    """Mark labelled triples exactly once. Independently sum fixed counts."""
    mats = matrices(p, d)
    s = len(mats)
    pos = {v: i for i, v in enumerate(mats)}
    perms = list(permutations(range(p)))
    moves = [[[pos[transform(p, val, u, v)] for val in mats] for v in perms]
             for u in perms]
    axes = range(len(perms))
    fixed = [[sum(i == j for i, j in enumerate(line)) for line in block] for block in moves]
    total = sum(fixed[u][v]*fixed[v][w]*fixed[w][u] for u, v, w in product(axes, repeat=3))
    predicted, remainder = divmod(total, len(perms)**3)
    assert remainder == 0
    unseen = bytearray([1])*(s**3)
    records = []
    for idx in range(s**3):
        if not unseen[idx]:
            continue
        a, rem = divmod(idx, s*s)
        b, c = divmod(rem, s)
        orbit = {s*(s*moves[i][j][a] + moves[j][k][b])+moves[k][i][c]
                 for i, j, k in product(axes, repeat=3)}
        assert min(orbit) == idx and len(perms)**3 % len(orbit) == 0
        for v in orbit:
            assert unseen[v]
            unseen[v] = 0
        records.append(((mats[a], mats[b], mats[c]), len(orbit)))
    assert len(records) == predicted and sum(n for _, n in records) == s**3
    return records, predicted


def layers(p, mats):
    return graph(3*p, ((i*p+b//p, (i+1) % 3*p+b % p)
                       for i, m in enumerate(mats) for b in bits(m)))


def connected(near):
    mask = frontier = 1
    while frontier:
        idx = (frontier & -frontier).bit_length()-1
        frontier ^= 1 << idx
        frontier |= near[idx] & ~mask
        mask |= near[idx]
    return mask == (1 << len(near))-1


def cores(outgoing):
    """Enumerate simple circuits starting at their least vertex, then minimize."""
    cycles = set()

    def follow(at, taken, root):
        options = outgoing[at]
        if options & root:
            cycles.add(taken)
            # Any longer circuit down this branch is a nonminimal superset.
            return
        for v in bits(options & ~taken & ~(root-1)):
            follow(v, taken | (1 << v), root)

    for i in range(len(outgoing)):
        follow(i, 1 << i, 1 << i)
    keep = []
    for q in sorted(cycles, key=lambda c: (c.bit_count(), c)):
        if all(old & ~q for old in keep):
            keep.append(q)
    return tuple(keep)


def split_and_erase(n, candidates):
    @cache
    def disjoint(room):
        best = ()
        for key in candidates:
            if key & ~room:
                continue
            child = (key, *disjoint(room ^ key))
            if len(child) > len(best):
                best = child
        return best

    pick = disjoint((1 << n)-1)
    for cost in range(len(pick), n+1):
        for removed in combinations(range(n), cost):
            loss = sum(1 << i for i in removed)
            if all(loss & key for key in candidates):
                return pick, loss
    raise AssertionError("hitting set missing")


def experiment(p, mats):
    near = layers(p, mats)
    targets = [(1 << p)-1 << (((i+1) % 3)*p) for i in range(3)]
    out = tuple(v & targets[i//p] for i, v in enumerate(near))
    choices = cores(out)
    pack, remove = split_and_erase(3*p, choices)
    return near, choices, pack, remove
