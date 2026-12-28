"""Read-only independent replay. Run in this directory with python3.14 -B."""
from collections import Counter
from itertools import product
import json

if not __debug__:
    raise RuntimeError("Assertions must be enabled")

box = [complex(i, j) for i, j in product(range(-1, 2), repeat=2)]
base = {1j, 1+2j, 2, 2+1j, 2+2j}


def advance(s):
    # Count closed squares, including the cell itself.
    count = {}
    for x in s:
        for delta in box:
            y = x + delta
            count[y] = count.get(y, 0) + 1
    return {y for y, n in count.items() if n == 3 or n == 4 and y in s}


def canon(s):
    origin = min(z.real for z in s) + min(z.imag for z in s)*1j
    return frozenset(z-origin for z in s)


def points(s):
    return sorted([int(z.real), int(z.imag)] for z in s)


def move(s, offset):
    return {z+offset for z in s}


def track(s, n):
    path = [s]
    for _ in range(n):
        path.append(advance(path[-1]))
    return path


phases = list(map(canon, track(base, 3)))
templates = {canon({z*w for z in p}) for p in phases for w in (1, -1, 1j, -1j)}
assert len(templates) == 16


def detect(s):
    # Translate templates onto live anchors. Reject touching cells by a halo test.
    def alone(t, world):
        return t <= world and all(x+d not in world-t for x in t for d in box)

    result = []
    for g in templates:
        anchor = min(g, key=lambda z: (z.real, z.imag))
        for cell in s:
            t = move(g, cell-anchor)
            if alone(t, s) and all(alone(a, b) for a, b in zip(track(t, 4), track(s, 4))):
                result.append(points(t))
    return sorted(result)


def records(path):
    with open(path) as f:
        yield from map(json.loads, f)


pairs, cuts = records('pairs.jsonl'), records('cuts.jsonl')
first, second, release, later = Counter(), Counter(), Counter(), Counter()
parents = Counter()
for p, q, u, d in product(range(4), range(4), [1, -1], range(-10, 11)):
    k = [p, q, u, d]
    a = set(phases[p])
    b = move(canon({z.conjugate() if u == 1 else -z for z in phases[q]}),
             d + (16 if u == -1 else 0) + 16j)
    A, B, both = [track(x, 80) for x in (a, b, a | b)]
    i = next((j for j in range(1, 81) if both[j] != A[j] | B[j]), None)
    out = detect(both[80])
    old = sum(points(x[80]) in out for x in (A, B))
    assert next(pairs) == dict(k=k, start=points(a | b), first=i, end=points(both[80]),
                               out=out, old=old)
    first[bool(i), len(out), old, bool(both[80])] += 1
    if i is None:
        continue
    h = i-1
    flags = Counter()
    for side, (X, Y) in enumerate(((A, B), (B, A))):
        assert not X[h] & Y[h]
        for rc in points(X[h]):
            bit = complex(*rc)
            start = both[h] - {bit}
            path = track(start, 80-h)
            solo = track(X[h]-{bit}, 80-h)
            diff = next((j for j in range(1, len(path))
                         if path[j] != solo[j] | Y[h+j]), None)
            clash = diff == 1
            end = path[-1]
            out = detect(end)
            other, own = points(Y[80]) in out, points(X[80]) in out
            same = end == Y[80]
            assert next(cuts) == dict(k=k, h=h, side=side, cell=rc, overlap=False,
                                      before=points(both[h]), after=points(start), clash=clash,
                                      end=points(end), out=out, other=other, own=own, same=same)
            second[clash, other, own, len(out), same] += 1
            flags.update(dict(other=other, same=same, new=len(out)>own+other,
                              clash=clash, clear=not clash, late=bool(diff and diff>1),
                              never=diff is None, through=other and bool(diff)))
            if not clash:
                later[diff is not None, other] += 1
    parents.update(key for key, value in flags.items() if value)
    release[flags['other']] += 1

assert next(pairs, None) is None and next(cuts, None) is None
assert first == {(False, 2, 2, True):316, (True, 0, 0, True):180,
                 (True, 0, 0, False):144, (True, 1, 0, True):32}
assert second == {(True, False, False, 0, False):2744, (False, False, False, 0, False):524,
                  (False, True, False, 1, True):118, (True, False, False, 1, False):104,
                  (False, True, False, 1, False):58, (False, False, False, 1, False):12}
assert release == {0:236, 1:72, 2:40, 3:8}
assert parents == dict(clash=356, clear=296, late=276, other=120, never=120, new=108, same=98)
assert later == {(True, False):536, (False, True):176}
print('parents', parents, 'delayed difference x release', later)
print('PASS', first.total(), 'pairs', second.total(), 'cuts')
