"""Small independent search. Do not move the origin or infer inverse actions."""
from collections import Counter, deque
from itertools import product


def world(m, n):
    far = {}
    neg = {}
    edges = {}
    for p in product(range(m), repeat=n):
        far[p] = neg[p] = 0
        for i, a in enumerate(p):
            b = p[(i + 1) % n]
            if b == (a - 1) % m:
                neg[p] |= 1 << i
            elif b != a and b != (a + 1) % m:
                far[p] |= 1 << i
    for p, mask in far.items():
        options = []
        if mask:
            for i, a in enumerate(p):
                if (a - 1) % m not in (p[i - 1], p[(i + 1) % n]):
                    q = p[:i] + ((a + 1) % m,) + p[i + 1:]
                    assert far[q] & ~mask == 0
                    options.append((q, mask & neg[q], i))
        edges[p] = options
    return far, edges


def walk(p, far, edges):
    # Value None for the count vector means that shortest paths disagree.
    start = p, 0
    queue = deque([start])
    labels = {start: (0, (0,) * len(p))}
    answer = {}

    def combine(book, key, depth, counts):
        if key not in book:
            book[key] = depth, counts
            return True
        d, c = book[key]
        assert d <= depth
        if d == depth and c != counts:
            book[key] = d, None
        return False

    while queue:
        node = queue.popleft()
        u, signs = node
        d, c = labels[node]
        if not far[u]:
            combine(answer, signs, d, c)
            continue
        for v, flag, i in edges[u]:
            next_node = v, signs | flag
            inc = None if c is None else c[:i] + (c[i] + 1,) + c[i + 1:]
            if combine(labels, next_node, d + 1, inc):
                queue.append(next_node)
    return answer


def lower(x):
    # Propagate the lower bounds until stationary, independently of a path scan.
    z = [0] * len(x)
    for _ in range(len(x)):
        old = z[:]
        for i in range(len(x)):
            j = (i + 1) % len(x)
            z[i] = max(z[i], old[j] + x[i] - 1)
            z[j] = max(z[j], old[i] - x[i] - 1)
        if z == old:
            return tuple(z)
    raise ValueError('unresolved bounds')


def main():
    print('m n starts assignments reached feasibility_error vector_error')
    for m in range(4, 8):
        for n in range(3, 6):
            far, edges = world(m, n)
            hist = Counter()
            total = reached = wrong = mismatch = 0
            first = None
            for tail in product(range(m), repeat=n - 1):
                p = (0,) + tail
                results = walk(p, far, edges)
                assert all(k & ~far[p] == 0 for k in results)
                reached += len(results)
                for signs in range(1 << n):
                    if signs & ~far[p]:
                        continue
                    total += 1
                    x = [(p[(i + 1) % n] - a) % m for i, a in enumerate(p)]
                    for i, a in enumerate(x):
                        if a == m - 1 or signs & (1 << i):
                            x[i] -= m
                    possible = abs(sum(x)) <= n
                    if (signs in results) != possible:
                        wrong += 1
                        first = first or (p, signs, 'bound')
                    if signs in results:
                        d, c = results[signs]
                        hist[sum(x) // m, d] += 1
                        if possible and (c != lower(x) or sum(c) != d):
                            mismatch += 1
                            first = first or (p, signs, 'minimum')
            print(m, n, m ** (n - 1), total, reached, wrong, mismatch, flush=True)
            if first:
                print('#', *first)
            for w in sorted({w for w, d in hist}):
                print('D', m, n, w, *(hist[w, i] for i in range(1 + max(
                    d for t, d in hist if t == w))), flush=True)


if __name__ == '__main__':
    main()
