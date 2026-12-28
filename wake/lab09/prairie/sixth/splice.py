"""Exact same-history counts. No file access."""
from collections import Counter
from itertools import combinations
from math import comb, factorial, prod

T = 12


def matchings(vertices):
    if not vertices:
        yield ()
        return
    x, *tail = vertices
    for i, y in enumerate(tail):
        for rest in matchings(tail[:i] + tail[i+1:]):
            yield ((x, y),) + rest


def ordered(edges):
    return tuple(sorted(tuple(sorted(e)) for e in edges))


def join(m, uv):
    u, v = uv
    if uv in m:
        return m
    rest = [e for e in m if u not in e and v not in e]
    ends = set(range(2*len(m))) - {u, v} - {i for e in rest for i in e}
    return ordered(rest + [uv, ends])


def switches(m):
    for a, b in combinations(m, 2):
        rest = tuple(e for e in m if e != a and e != b)
        for alt in matchings(sorted(a+b)):
            p = ordered(rest + alt)
            if p > m:
                yield p


def first(n):
    balls = list(matchings(range(n)))
    cuts = list(combinations(range(n), 2))
    update = {m: [join(m, c) for c in cuts] for m in balls}
    counts = Counter()
    rows = 0
    for m in balls:
        for p in switches(m):
            rows += 1
            diff = set(m) ^ set(p)
            four = {i for e in diff for i in e}
            assert len(four) == 4
            row = Counter()
            for c, x, y in zip(cuts, update[m], update[p], strict=True):
                kind = 'input_edge' if c in diff else 'other_' + str(len(set(c) & four))
                assert len(set(x) ^ set(y)) in (0, 4)
                row[kind + ('_equal' if x == y else '_different')] += 1
            if rows == 1:
                pattern = row
            assert row == pattern
            counts.update(row)
    assert rows == len(balls) * comb(n//2, 2)
    return dict(boards=len(balls), switches=rows, cases=counts,
                common_pattern=pattern, permutations_per_target=2**(n//2)*factorial(n//2))


# The first four slots carry the moving difference. A live initial
# difference tip is 2, any other live original is 1, a replacement is 0.
# Other slots are grouped by the common edges of the two boards.
def reduce_state(active, common):
    return tuple(sorted(active)), ordered(common)


def survivor_moves(state):
    active, common = state
    n = 4 + 2*len(common)
    bits = list(active) + [b for e in common for b in e]
    links = [(i, i+1) for i in range(4, n, 2)]
    moves = Counter()
    for u, v in combinations(range(n), 2):
        if v < 4:
            continue
        keep = [e for e in links if u not in e and v not in e]
        extra = set(range(4, n)) - {u, v} - {i for e in keep for i in e}
        next_four = list(active)
        if u < 4:
            next_four[u] = bits[extra.pop()]
        elif extra:
            keep.append(tuple(extra))
        rest = [(bits[i], bits[j]) for i, j in keep] + [(0, 0)]
        moves[reduce_state(next_four, rest)] += 1
    assert sum(moves.values()) == comb(n, 2) - 6
    return moves


def covered(n, k, t):
    # Histories hitting each of k specified original slots.
    return sum((-1)**j*comb(k, j)*comb(n-j, 2)**t for j in range(k+1))


def history(n):
    cache = {}
    states = Counter({((2,)*4, ((1, 1),)*(n//2-2)): 1})
    rows = []
    for t in range(T+1):
        living = sum(states.values())
        assert living == (comb(n, 2)-6)**t
        four = total = 0
        for (active, common), w in states.items():
            if 2 not in active:
                four += w
                if not any(active) and not any(map(any, common)):
                    total += w
        rows.append(dict(t=t, histories=comb(n, 2)**t, different=living,
                         hit_four=covered(n, 4, t), hit_all=covered(n, n, t),
                         different_hit_four=four, different_hit_all=total))
        if t == T:
            break
        new = Counter()
        for s, w in states.items():
            if s not in cache:
                cache[s] = survivor_moves(s)
            for k, mult in cache[s].items():
                new[k] += w * mult
        states = new
    return rows


def example():
    # No changes of coordinates. Greedily retire tips, then choose a
    # splice minimizing the number of original edges in either board.
    m, p, q = list(matchings(range(4)))
    common = ((4, 5), (6, 7), (8, 9))
    boards = [a+common for a in (m, p, q)]
    original = set().union(*boards)
    live = set(range(10))
    trace = [dict(boards=boards, live=sorted(live))]
    for _ in range(T):
        options = []
        for c in combinations(range(10), 2):
            nxt = [join(a, c) for a in boards]
            if len(set(nxt)) == 3:
                shared = len(original & set().union(*nxt))
                options.append((len(live-set(c)), shared, c in boards[0], c, nxt))
        _, _, _, c, boards = min(options)
        live.difference_update(c)
        trace.append(dict(cut=c, boards=boards, live=sorted(live)))
    return trace


def result():
    return dict(first=first(10), counts=history(10), trace=example())


if __name__ == '__main__':
    import json
    print(json.dumps(result(), separators=(',', ':')))
