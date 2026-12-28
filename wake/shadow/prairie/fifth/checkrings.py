"""Reconstruct each wiring in P coordinates. No generator import."""
from collections import Counter
from itertools import permutations
from math import factorial
from pathlib import Path

from audit import inverse_record


def halves(m):
    for mask in range(1 << max(m-1, 0)):
        if mask & (mask >> 1):
            continue
        h = list(range(m))
        for i in range(m - 1):
            if mask & (1 << (m - 2 - i)):
                h[i], h[i + 1] = h[i+1], h[i]
        yield h


def layouts(n):
    if n <= 11:
        for a in range(1, n-1):
            slots = [x for x in range(1, n) if x != n-a and x != n-a-1]
            for rest in permutations(sorted(set(range(1, n)) - {a, a+1})):
                u = [0] * n
                u[n-a], u[n-a-1] = a, a+1
                for j, x in zip(slots, rest, strict=True):
                    u[j] = x
                yield a, u
    else:
        a = n // 2
        all_halves = list(halves(a-1))
        for x in all_halves:
            for y in all_halves:
                yield a, [0] + [i+1 for i in x] + [a+1, a] + [i+a+2 for i in y]


def inverse_wiring(a, u):
    n = len(u)
    # u[i] is A(a+i); B(A(i))=i+1, so B^-1(i+1)=A(i).
    ia = [0] * n
    ib = [0] * n
    for i, x in enumerate(u):
        ia[x] = (i + a) % n
        ib[(i + a + 1) % n] = x
    assert sorted(ia) == sorted(ib) == list(range(n))
    assert (ia[0], ia[a], ib[0], ib[a+1]) == (a, 0, a+1, 0)
    return ia, ib


def first_reverse(a, b):
    # Trace from the end backwards. Length parity determines the start phase.
    n = len(a)
    hit = [0, 0]
    for last in (0, 1):
        x = 0
        for i in range(n):
            start = last ^ (i & 1)
            x = b[a[x]] if start else a[b[x]]
            if x == 0:
                if hit[start] == 0 or hit[start] > i+1:
                    hit[start] = i+1
                break
    return tuple(hit)


def check_files():
    fib = [0, 1]
    for _ in range(15):
        fib.append(sum(fib[-2:]))
    for file, sizes in (("cycles.txt", (9, 10, 11)), ("tilings.txt", range(13, 32, 2))):
        lines = iter(Path(file).read_text().splitlines())
        for n in sizes:
            assert next(lines) == f"n={n}"
            total = factorial(n-2) if n <= 11 else fib[n//2]**2
            rows = [next(lines) for _ in range((total + 127)//128)]
            assert all(len(row) == 512 for row in rows[:-1])
            raw = "".join(rows)
            assert len(raw) == total * 4
            hist = Counter()
            for j, (a, u) in enumerate(layouts(n)):
                ia, ib = inverse_wiring(a, u)
                p, q, s, d = inverse_record(ia, ib)
                assert p == q == n
                x, y = first_reverse(ia, ib)
                key = (s, d, x, y)
                assert tuple(int(i, 32) for i in raw[4*j:4*j+4]) == key
                hist[key] += 1
                if n > 11:
                    assert s == n-1
                if s == n-1:
                    assert n % 2 and d == x == y == n - sum(i > v for i, v in enumerate(u))
            assert hist.total() == total
            assert max(k[1] for k in hist) == n - 2 + n%2
            print("n, total, s=n-1, miss 0, miss both, suboptimal:",
                  n, total, sum(c for (s,d,x,y),c in hist.items() if s == n-1),
                  sum(c for (s,d,x,y),c in hist.items() if x in (0,n)),
                  sum(c for (s,d,x,y),c in hist.items() if x in (0,n) and y in (0,n)),
                  sum(c for (s,d,x,y),c in hist.items() if d not in (x,y)))
        assert next(lines, None) is None


if __name__ == "__main__":
    check_files()
