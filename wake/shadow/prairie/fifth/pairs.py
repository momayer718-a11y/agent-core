"""Enumerate every labelled pair. Run to stdout, one block per size."""
from itertools import permutations


def maps(n, partner):
    rest = [i for i in range(1, n) if i != partner]
    for dest in permutations(rest):
        row = [partner] + [0] * (n - 1)
        for i, j in zip(rest, dest):
            row[i] = j
        yield tuple(row)


def first(f, h):
    """Pure return, best return with an optional switch from f to h."""
    # Enumerate nonempty f prefixes, then trace h until return or cutoff.
    pos = f[0]
    t = 1
    best = len(f)
    while pos:
        j = pos
        for k in range(t + 1, best):
            j = h[j]
            if not j:
                best = k
                break
        pos = f[pos]
        t += 1
    return t, min(best, t)


def record(a, b):
    f = tuple(b[j] for j in a)
    h = tuple(a[j] for j in b)
    p, r = first(f, h)
    q, t = first(h, f)
    s = min(r, t)
    frontier = {0}
    for d in range(1, s + 1):
        frontier = {f[i] for i in frontier} | {h[i] for i in frontier}
        if 0 in frontier:
            return f"{p}{q}{s}{d}"
    raise AssertionError("missed a known return")


def rows():
    for n in range(3, 9):
        yield f"n={n}"
        right = list(maps(n, 2))
        for a in maps(n, 1):
            yield "".join(record(a, b) for b in right)


if __name__ == "__main__":
    for line in rows():
        print(line)
