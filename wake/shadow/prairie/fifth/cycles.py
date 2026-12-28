"""Canonical P order. Write compact records in permutation or tiling order."""
from itertools import permutations


def tiles(start, end):
    if start == end:
        yield ()
    else:
        for t in tiles(start + 1, end):
            yield (start,) + t
        if start + 1 < end:
            for t in tiles(start + 2, end):
                yield (start + 1, start) + t


def rings(n):
    if n <= 11:
        for a in range(1, n - 1):
            other = [x for x in range(1, n) if x not in (a, a + 1)]
            j = n - a - 2
            for w in permutations(other):
                yield a, (0,) + w[:j] + (a + 1, a) + w[j:]
    else:
        a = n // 2
        right = list(tiles(a + 2, n))
        for left in tiles(1, a):
            for tail in right:
                yield a, (0,) + left + (a + 1, a) + tail


def alt(n, q, start):
    pos = 0
    for j in range(1, n + 1):
        pos = q[pos] if start else (pos + 1) % n
        if not pos:
            return j
        start = 1 - start
    return 0


def measure(u):
    n = len(u)
    s = n - max(abs(i - j) for i, j in enumerate(u))
    q = [0] * n
    for i, j in zip(u, u[1:]):
        q[i] = j
    dist = [0] * n
    queue = [0]
    for i in queue:
        for j in ((i + 1) % n, q[i]):
            if not j:
                return s, dist[i] + 1, alt(n, q, 0), alt(n, q, 1)
            if not dist[j]:
                queue.append(j)
                dist[j] = dist[i] + 1
    raise AssertionError


def rows():
    alphabet = "0123456789abcdefghijklmnopqrstuv"
    for n in (9, 10, 11, *range(13, 32, 2)):
        yield f"n={n}"
        row = []
        for a, u in rings(n):
            record = measure(u)
            row.append("".join(alphabet[x] for x in record))
            if len(row) == 128:
                yield "".join(row)
                row.clear()
        if row:
            yield "".join(row)


if __name__ == "__main__":
    for line in rows():
        print(line)
