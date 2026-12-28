"""Two copies of a cyclic sorting network, plus an exact reset."""
from csv import DictWriter
from io import StringIO
from random import Random


def table(rows):
    rows = iter(rows)
    first = next(rows)
    out = StringIO()
    writer = DictWriter(out, fieldnames=list(first), lineterminator="\n")
    writer.writeheader()
    writer.writerow(first)
    writer.writerows(rows)
    return out.getvalue()


def fixture(n, seed):
    rng = Random(seed)
    ring = list(range(n))
    rng.shuffle(ring)
    nxt = dict(zip(ring, ring[1:] + ring[:1]))
    terminals = dict(zip(rng.sample(range(n), 2), (-1, -2)))
    graph = []
    for v in range(n):
        other = (terminals[v] if v in terminals else
                 rng.choice([u for u in range(n) if u not in (v, nxt[v])]))
        graph.append((nxt[v], other))
    bits = sum(rng.randrange(2) << v for v in range(n))
    a, b = rng.sample(range(n), 2)
    order = list(range(n))
    rng.shuffle(order)
    return graph, bits, a, b, order


def send(graph, bits, v, counts=None):
    while v >= 0:
        if counts is not None:
            counts[v] += 1
        u = graph[v][(bits >> v) & 1]
        bits ^= 1 << v
        v = u
    return bits, int(v == -2)


def reset_send(graph, state, v):
    while v >= 0:
        state[v] = 1 - state[v]
        v = graph[v][1 - state[v]]
    return int(v == -2)


def trial(n, seed):
    graph, bits, a, b, order = fixture(n, seed)
    x, l = send(graph, bits, a)
    y, r = send(graph, bits, b)
    reset = [(x >> i) & 1 for i in range(n)]
    diff = r - l
    peak = abs(diff)
    hits = time = cover = first = 0
    visits = [[0] * n for _ in range(2)]
    seen = {(x, y): (0, hits, diff)}
    start = length = per_hits = drift = None
    for rnd in range(1, 65537):
        for v in order:
            time += 1
            x, l1 = send(graph, x, v, None if cover else visits[0])
            y, r1 = send(graph, y, v, None if cover else visits[1])
            assert reset_send(graph, reset, v) == l1
            if l1 != r1:
                first = first or time
                hits += 1
                diff += r1 - l1
                peak = max(peak, abs(diff))
            if not cover and min(visits[0]) >= 2 and min(visits[1]) >= 2:
                cover, unequal = time, int(x != y)
        assert x == sum(k << i for i, k in enumerate(reset))
        if (x, y) in seen:
            start, prior, old = seen[x, y]
            length = rnd - start
            per_hits, drift = hits - prior, diff - old
            break
        seen[x, y] = rnd, hits, diff
    # If the pair already returned after a single round, finish checking coverage.
    if not cover:
        assert rnd == 1 and start == 0
        for t, v in enumerate(order, n + 1):
            x, l1 = send(graph, x, v, visits[0])
            y, r1 = send(graph, y, v, visits[1])
            assert reset_send(graph, reset, v) == l1
            if min(visits[0]) >= 2 and min(visits[1]) >= 2:
                cover, unequal = t, int(x != y)
                break
    assert 1 <= cover <= 2 * n
    gate = 'zero' if l != r else 'early' if 0 < first <= cover else 'in'
    return dict(n=n, seed=seed, a=a, b=b, zero='LR'[l]+'LR'[r], cover=cover,
                unequal=unequal, gate=gate, first=first, rounds=rnd, hits=hits,
                start=start, period=length, per_hits=per_hits, drift=drift, peak=peak)


def rows():
    for n, base in zip((8, 10, 12), (61000, 62000, 63000)):
        for seed in range(base, base + 512):
            yield trial(n, seed)


if __name__ == '__main__':
    print(table(rows()), end='')
