"""Contact, passage and a separate discharge queue in an integer model."""

from dataclasses import dataclass
from functools import lru_cache
from itertools import product
from typing import NamedTuple


@dataclass(frozen=True, slots=True)
class Case:
    key: str
    n: int
    height: int
    loss: int
    slope: int
    width: int
    shift: int
    x: int
    y: int
    insert: str
    phase: int
    last: int


def cases(held=False):
    common = (("none", "far", "one", "both"), (1, 3, 4, 5, 6, 8) if held else (1, 4, 5, 8),
              (0, 1))
    if held:
        axes = ((48, 64), (6, 9), (1, 3), (1, 2), (1, 3), (0, 2, 3), ((4, 4), (3, 5), (5, 3)))
    else:
        axes = ((32,), (5, 7), (1, 2), (1,), (1, 2), (0, 1, 2), ((3, 3), (3, 4), (4, 3)))
    for i, args in enumerate(product(*axes, *common)):
        yield Case(("H" if held else "D")+str(i).zfill(5), *args[:6], *args[6], *args[7:])


class Piece(NamedTuple):
    half: int
    kind: str
    left: int
    right: int
    ridge: bool


def work(c):
    for half in (0, 1):
        def locate(k):
            return (c.n//2-k) % c.n if half else k % c.n
        left, right = locate(c.shift-c.width), locate(c.shift+c.width)
        plain = Piece(half, "before", left, right, False)
        yield plain
        if not half:
            yield plain
        yield Piece(half, "ridge", left, right, True)
        if c.insert != "none":
            a = locate(c.n//4) if c.insert == "far" else left
            b = right if c.insert == "both" else locate(c.n//4+1)
            yield Piece(half, "insert", a, b, False)
        yield Piece(half, "next", left, right, False)
        if not half or c.last:
            yield Piece(half, "repeat", left, right, False)


@lru_cache(maxsize=None)
def unload(arrival, phase):
    """Times from the three original arrivals. Equal releases use input order."""
    release = (arrival, phase, 10)
    size = (6, 2, 2)
    done = [0, 0, 0]
    free = 0
    for k in sorted(range(3), key=release.__getitem__):
        free = max(free, release[k])+size[k]
        done[k] = free
    if free > 24:
        raise ArithmeticError("undrained queue")
    return done[0], done[1]-phase, done[2]-10


class Contact(NamedTuple):
    a: int
    b: int
    u: int
    v: int
    geared: tuple
    direct: tuple
    extra: int


def write(c, surface, center, height):
    for j, value in enumerate(surface):
        gap = abs(j-center)
        surface[j] = max(value, height-c.slope*min(gap, c.n-gap))


def other_height(h):
    return {5: 7, 7: 5, 6: 9, 9: 6}[h]


def touch(c, jobs, mode="live"):
    """A later contact reads only the relaxed relief left by earlier passages."""
    r = [0]*c.n
    for i, p in enumerate(jobs):
        r = [max(0, k-c.loss) for k in r]
        a, b = r[p.left], r[p.right]
        u, v = max(0, c.x-a), max(0, c.y-b)
        extra = 2 if p.ridge and mode != "blank" else 0
        effort = 4 if u <= 1 and v <= 1 else 10
        yield Contact(a, b, u, v, unload(6+extra, c.phase), unload(effort+extra, c.phase), extra)
        r[p.left] = r[p.right] = 0
        if mode == "early" and i == 1:
            write(c, r, 0, c.height)
        if not p.ridge or mode == "blank":
            continue
        if p.half:
            write(c, r, c.n//2, c.height)
        elif mode not in ("erase", "early"):
            center = c.n//2 if mode == "opposite" else 0
            height = other_height(c.height) if mode == "swap" else c.height
            write(c, r, center, height)


def crossbar(travel):
    return int(travel <= 2)


def engage(u, v):
    return crossbar(u+v)


def act(c, contacts, linkage, arm):
    if arm in ("gear", "blank"):
        return (0,)*len(contacts)
    if arm == "fast":
        return (1,)*len(contacts)
    if arm == "fresh":
        return (linkage(c.x, c.y),)*len(contacts)
    actions = []
    for q in contacts:
        if arm == "stick" and actions and actions[-1]:
            actions.append(1)
        else:
            actions.append(linkage(q.u, q.v))
    return tuple(actions)
