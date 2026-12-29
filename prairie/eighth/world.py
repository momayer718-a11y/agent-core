"""Reversible mirrors, expiring films and a scanning rod. Only the centre row matters."""
import csv
from io import StringIO
from pathlib import Path
from random import Random
import sys

ROOT = Path(__file__).resolve().parent
CAP = 32768


def emit(name, header, rows):
    output = StringIO()
    csv.writer(output, lineterminator='\n').writerows([header.split(), *rows])
    blob = output.getvalue().encode()
    dest = ROOT / name
    if sys.argv[1:] == ['--write']:
        with dest.open('xb') as fp:
            fp.write(blob)
    elif sys.argv[1:]:
        raise ValueError("Run without arguments to compare, or --write in a fresh directory")
    if dest.read_bytes() != blob:
        raise ValueError(name)
    print(name, len(rows), "rows", len(blob), "bytes", flush=True)


def road(n, mask):
    moves = []
    for cell in range(n*n):
        row, col = divmod(cell, n)
        mirror = 1 if mask >> cell & 1 else 3
        for before in range(4):
            after = before ^ mirror
            step = (1, 0, -1, 0)[after]
            r = (row + (0, 1, 0, -1)[after]) % n
            c = (col + step) % n
            crossed = (col if step == 1 else c) if not row and not r else -1
            moves.append((4*(n*r+c) + after, crossed))
    assert len({x for x, _ in moves}) == len(moves)
    return moves


def masks(seed, n=6):
    rng = Random(seed)
    a = rng.getrandbits(n*n)
    rng.randrange(4*n*n)
    return a, rng.getrandbits(n*n)


def board(seed, n=6):
    a, b = masks(seed, n)
    return road(n, a), road(n, b), road(n, ~b)


def update(q, i, j, life):
    fresh = [x-1 if x else 0 for x in q]
    if i >= 0:
        fresh[i] = life
    if j >= 0:
        fresh[j] = life
    return tuple(fresh)


def paths(table, n=6, life=16):
    out = []
    for start in range(len(table)):
        wet = here = cells = 0
        route = []
        z, q = start, (0,)*n
        for j in range(2*n*n+n):
            x = j % n
            cells |= 1 << (z//4)
            if q[x]:
                wet |= 1 << j
            if z//4 == (x+3) % n:
                here |= 1 << j
            route.append((z, q))
            z, i = table[z]
            q = update(q, i, -1, life)
        out.append((wet, here, cells, route))
    return out


def starts(tables, n=6, life=16):
    """First actual hit. No light film on that edge because its orbit avoids both ends."""
    heavy, light = [paths(r, n, life) for r in tables[:2]]
    ends = [(1 << x) | (1 << ((x+1) % n)) for x in range(n)]
    previous = [sum(1 << k for k in range(j % n, j, n)) for j in range(2*n*n+n)]
    for a, (left, _, av, u) in enumerate(heavy):
        if not left:
            continue
        for b, (right, there, bv, v) in enumerate(light):
            hits = there & (left | right)
            if not hits:
                continue
            j = (hits & -hits).bit_length() - 1
            x = j % n
            if bv & ends[x] or left & previous[j]:
                continue
            first, second = u[j], v[j]
            assert first[1][x] and not second[1][x]
            q = tuple(map(max, first[1], second[1]))
            yield (a, b, j+1, x, int(not (av & bv))), (x, first[0], second[0], q)


def canonical(track):
    i = track.index(min(track))
    return tuple(track[i:] + track[:i])
