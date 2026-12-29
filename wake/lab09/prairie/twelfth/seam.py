"""One deterministic site update. No inspection of the rest of the ring."""
from itertools import product

# Immutable input is separate. Each writable cell is (s, t, stamp, live, register).
RADIX = (2, 2, 5, 3)
PARTS = tuple(product(*(range(k) for k in RADIX)))


def pack(direction, expected, phase, selector):
    return 30*direction + 15*expected + 3*phase + selector


def combine(a, b, sign):
    return pack(*((x + sign*y) % r for x, y, r in zip(PARTS[a], PARTS[b], RADIX)))


ADD = tuple(tuple(combine(a, b, 1) for b in range(60)) for a in range(60))
SUB = tuple(tuple(combine(a, b, -1) for b in range(60)) for a in range(60))


def at(left, cell, right, x):
    """Only the returned cell can be written. Event names are for observation."""
    s, t, stamp, live, q = cell
    near_left = left[0] == s
    near_right = right[0] == s
    if near_left == near_right:
        if near_left:
            return (1-s, t, stamp, live, q), "pair"
        return cell, "idle"

    other, far = (left, right) if near_left else (right, left)
    d, c, p, z = PARTS[ADD[q][other[4]]]
    if d != near_left:
        return (s, t, stamp, live, ADD[q][1]), "prepare"

    event = "pass"
    if other[1] == t:
        equal = c == stamp
        if z == 0 and (not equal or p in (1, 2)):
            if not equal:
                event = "chase"
                c = 1 - far[2]
            else:
                event = "judge"
                new = p - 1
                c = far[2] if d == new else stamp
                d = new
            q = SUB[pack(d, c, 0, 0)][far[4]]
            return (1-s, 1-t, stamp, live, q), event
        stamp = c = int(z == 2)
        if equal and p in (3, 4):
            p = 0
            event = "count"
        else:
            p = 4
            event = "clear" if equal else "heal"
    if p == 4:
        live = 1
    elif live and not (p >> x) & 1:
        p |= 1 << x
        live = 0
    q = SUB[pack(d, c, p, 0)][far[4]]
    return (1-s, t, stamp, live, q), event


def mask(cells, column):
    """External observer only. Bit i describes the edge from i to i+1."""
    return sum(1 << i for i, cell in enumerate(cells)
               if cell[column] == cells[(i+1) % len(cells)][column])


def head(cells, i):
    a, b = cells[i][4], cells[(i+1) % len(cells)][4]
    return PARTS[ADD[a][b]]


def first(bits):
    return (bits & -bits).bit_length()-1


def spins(n):
    """One representative with a single equal edge at zero."""
    return (0,) + tuple(i % 2 for i in range(n-1))
