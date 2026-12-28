"""Search from the public task model. No live world is supplied to search()."""
from functools import lru_cache
from itertools import permutations, product
from station import PRICE, material, occupied

BOOKS = tuple("".join(p) for p in permutations("ABC"))
LEAVES = tuple("".join(a) for a in product("?CR", repeat=3))


def search(stage, floor):
    # All possible loadings are considered, not the one being played.
    views = {p: material(stage, p, floor) for p in BOOKS}
    need = {p: set(occupied(p, floor)) for p in BOOKS}
    probes = tuple(sorted(views[BOOKS[0]]))

    @lru_cache(None)
    def cheapest(possible, available, quota):
        choices = []
        for leaf in LEAVES:
            if 3 - leaf.count("?") < quota:
                continue
            retry = {n for n, a in zip("ABC", leaf) if a == "R"}
            closed = {n for n, a in zip("ABC", leaf) if a == "C"}
            if all(retry <= need[p] and not closed & need[p] for p in possible):
                choices.append((2 * len(retry), "end:" + leaf, {"act": leaf}))
        for key in available:
            parts = {}
            for p in possible:
                parts.setdefault(views[p][key], []).append(p)
            if len(parts) == 1:
                continue
            rest = tuple(k for k in available if k != key)
            children = {x: cheapest(tuple(cell), rest, quota) for x, cell in parts.items()}
            if all(item is not None for item in children.values()):
                cost = PRICE[key] + max(item[0] for item in children.values())
                node = {"read": key, "next": {k: v[1] for k, v in children.items()}}
                choices.append((cost, "read:" + key, node))
        if choices:
            cost, _, node = min(choices, key=lambda item: item[:2])
            return cost, node
        return None

    frontier = [cheapest(BOOKS, probes, q) for q in range(4)]
    programs = {}
    for budget in range(11):
        quota = max(q for q, result in enumerate(frontier) if result and result[0] <= budget)
        cost, tree = frontier[quota]
        programs[str(budget)] = {"guarantee": quota, "cost": cost, "tree": tree}
    return programs


def act(tree, read):
    """The live policy sees only paid answers. A removed input causes handoff."""
    while "read" in tree:
        value = read(tree["read"])
        if value is None:
            return "???"
        tree = tree["next"][value]
    return tree["act"]
