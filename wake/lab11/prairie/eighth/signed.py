"""Shortest first contacts, with each distant edge's approach prescribed."""
from array import array
from collections import Counter, deque
from itertools import product


def minimum(x):
    """Lower bounds from both orientations of simple paths, including length zero."""
    n = len(x)
    v = [0] * n
    a = b = 0
    for j in range(2 * n):
        i = j % n
        a = max(0, a + x[-1 - i] - 1)
        b = max(0, b - x[i] - 1)
        v[-1 - i] = max(v[-1 - i], a)
        v[(i + 1) % n] = max(v[(i + 1) % n], b)
    return v


def encode(x, limit):
    code = 0
    for a in x:
        code = (2 * limit + 1) * code + a + limit
    return code


def reverse(m, n):
    limit = m - 2
    base = 2 * limit + 1
    # In each prefix the sum fixes the last digit modulo m. At most two slots.
    def slot(k):
        prefix, last = divmod(k, base)
        return 2 * prefix + (last >= m)

    size = 2 * base ** (n - 1)
    dist = bytearray([255]) * size
    ways = array('Q', [0]) * size
    queue = deque()
    for x in product((-1, 0, 1), repeat=n):
        if sum(x) % m == 0:
            k = encode(x, limit)
            dist[slot(k)] = 0
            queue.append(k)
    place = [base ** i for i in reversed(range(n))]
    undo = [place[i] - place[i - 1] for i in range(n)]
    # Seven count bytes at most, with a separate disagreement flag.
    many = 1 << 63
    add = [1 << (8 * i) for i in range(n)]
    while queue:
        k = queue.popleft()
        j = slot(k)
        d, counts = dist[j], ways[j]
        assert d < 254
        # Undo tick i: lower the incoming difference, raise the outgoing.
        # A near edge may never leave [-1,1] in the forward direction.
        incoming = k % base - limit
        for i, p in enumerate(place):
            outgoing = k // p % base - limit
            if (incoming != -limit and incoming != 2 and
                    outgoing != limit and outgoing != -2):
                h = k + undo[i]
                s = slot(h)
                if dist[s] == 255:
                    dist[s] = d + 1
                    ways[s] = counts + add[i]
                    queue.append(h)
                elif dist[s] == d + 1 and ways[s] != counts + add[i]:
                    ways[s] |= many
            incoming = outgoing
    return dist, ways


def cases(m, n):
    limit = m - 2
    for k, start in enumerate(product(range(-limit, limit + 1), repeat=n - 1)):
        residue = (limit - sum(start)) % m
        for j, digit in enumerate(range(residue, 2 * limit + 1, m)):
            yield 2 * k + j, start + (digit - limit,)


def inspect(m, n):
    dist, ways = reverse(m, n)
    total = feasible = reached = wrong = cost = different = mismatch = 0
    hist = Counter()
    first = {}
    for s, x in cases(m, n):
        total += 1
        w = sum(x) // m
        allowed = abs(m * w) <= n
        found = dist[s] != 255
        feasible += allowed
        reached += found
        if allowed != found:
            wrong += 1
            first.setdefault('feasible', x)
        if not found:
            continue
        hist[w, dist[s]] += 1
        if ways[s] >> 63:
            different += 1
            first.setdefault('different', x)
        if allowed:
            v = minimum(x)
            if sum(v) != dist[s]:
                cost += 1
                first.setdefault('distance', x)
            if ways[s] & ((1 << 63) - 1) != int.from_bytes(bytes(v), 'little'):
                mismatch += 1
                first.setdefault('counts', x)
    assert reached == len(dist) - dist.count(255)
    print(m, n, total, feasible, reached, max(d for w, d in hist), wrong, cost,
          different, mismatch, flush=True)
    for k, x in sorted(first.items()):
        print('#', m, n, k, *x)
    for w in sorted({w for w, d in hist}):
        print('D', m, n, w, *(hist[w, i] for i in range(1 + max(
            d for t, d in hist if t == w))), flush=True)


def main():
    print('m n assignments predicted reached max_distance feasibility_error '
          'distance_error nonunique_counts vector_error')
    for m in range(4, 8):
        for n in range(3, 8):
            inspect(m, n)


if __name__ == '__main__':
    main()
