"""Closed form replay, with all states in target/other order."""
from itertools import product

PATHS = ["".join(seq) for seq in product("TO", repeat=3)]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def price(start, prefix):
    return [max(4, start[0] - 3 * prefix.count("T")), max(4, start[1] - prefix.count("O"))]


def walk(start, path, frozen=False):
    require(path in PATHS, "three valid actions required")
    states = [price(start, "" if frozen else path[:k]) for k in range(4)]
    cost = [states[j]["TO".index(a)] for j, a in enumerate(path)]
    return dict(path=path, cost=cost, total=sum(cost), states=states)


def greedy(start, sides):
    path = ""
    for _ in range(3):
        t, o = price(start, path)
        path += "T" if t < o or (t == o and sides[0] == "东") else "O"
    return walk(start, path)


def optimum(start):
    return min(walk(start, p)["total"] for p in PATHS)


def margin(v):
    return v[1] - v[0]


def budget(x, n):
    extra = x[0] - n[0]
    saving = n[1] - x[1]
    net = saving - extra
    return dict(extra=extra, saving=saving, net=net,
                result="no_extra" if extra <= 0 else "surplus" if net > 0 else "even" if net == 0 else "short")
