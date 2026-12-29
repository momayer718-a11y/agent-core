"""A single writable site in the limit. Three cells in, one cell out."""
from itertools import product

RADIX = (2, 2, 6, 3)
CODE = tuple(product(*(range(k) for k in RADIX)))


def pack(d, f, p, z):
    return 36*d + 18*f + 3*p + z


def arithmetic(a, b, sign):
    return pack(*((x+sign*y) % k for x, y, k in zip(CODE[a], CODE[b], RADIX)))


PLUS = tuple(tuple(arithmetic(i, j, 1) for j in range(72)) for i in range(72))
MINUS = tuple(tuple(arithmetic(i, j, -1) for j in range(72)) for i in range(72))


def at(left, cell, right, x):
    """Cell = (s, t, expected_reset, live, register). Only x at this site is used."""
    s, t, w, live, q = cell
    a, b = left[0] == s, right[0] == s
    if a and b:
        return (1-s, t, w, live, q), "pair"
    if not (a or b):
        return cell, "idle"
    other, far = (left, right) if a else (right, left)
    d, fault, p, z = CODE[PLUS[other[4]][q]]
    delimiter = t == other[1]
    alarm = delimiter and (fault or p == 2-d)
    if d != a:
        if alarm:
            return (s, t, w, live, PLUS[q][1]), "prepare"
        return cell, "idle"

    if alarm and z != 1:
        turn = z == 2
        send = pack(d ^ turn, 1, 0, 0)
        return ((1-s, 1-t, w, live, MINUS[send][far[4]]),
                "reverse" if turn else "push")
    if alarm:
        p, event = 5, "restart"
    elif delimiter:
        p = 4 if p < 3 else 0
        event = "reset" if p == 4 else "count"
    else:
        event = "inside"

    if p >= 4:
        live = 1
    elif live and not (p & (1 << x)):
        live = 0
        p += 1 << x
    fault = 0
    if t == far[1]:
        fault = int(p != 5 and w != (p == 4))
        w = int(p < 3)
    send = pack(d, fault, p, 0)
    return (1-s, t, w, live, MINUS[send][far[4]]), event


# Observation and construction only. The local update above uses neither.
def read(cells, edge):
    return CODE[PLUS[cells[edge][4]][cells[(edge+1) % len(cells)][4]]]


def equal_edges(cells, field):
    return {i for i, c in enumerate(cells) if c[field] == cells[(i+1) % len(cells)][field]}


def paint(size, edges):
    colors = [0]
    for i in range(size-1):
        colors.append(colors[-1] ^ (i not in edges))
    assert (colors[-1] == 0) == (size-1 in edges)
    return colors


def words(cells, k):
    return "".join(str(c[k]) for c in cells)
