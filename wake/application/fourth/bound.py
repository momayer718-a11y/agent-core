"""Independent lower bound. No imports from the simulator or search."""
from itertools import combinations, permutations

ORDERS = ("A", "B", "C")
WORLD = list(permutations(ORDERS))


def status(p, mask):
    return tuple(mask[p.index(name)] for name in ORDERS)


def probes(stage, mask):
    channels = {}
    if stage in ("LMT", "MT"):
        channels["M"] = 2
    if stage == "LMT":
        channels["L"] = 1
    if stage != "N":
        for i in range(3):
            if mask[i] == "1":
                channels[f"T{i}"] = 3
    return channels


def answer(p, mask, key):
    if key == "M":
        return "".join(p)
    if key == "L":
        return "".join(c for c in ORDERS if mask[p.index(c)] == "0")
    return p[int(key[-1])]


def lower_bounds(stage, mask):
    # Give each hidden world an oracle choosing its most helpful subset for free.
    # Even this relaxation must pay for the chosen observations and retry actions.
    prices = probes(stage, mask)
    worst = [0] * 4
    for actual in WORLD:
        best = [float("inf")] * 4
        for length in range(len(prices) + 1):
            for keys in combinations(prices, length):
                indistinguishable = [status(q, mask) for q in WORLD
                                     if all(answer(q, mask, k) == answer(actual, mask, k)
                                            for k in keys)]
                fixed = [set(column) for column in zip(*indistinguishable)]
                sent = fixed.count({"0"})
                unsent = fixed.count({"1"})
                for quota in range(sent + unsent + 1):
                    fee = sum(prices[k] for k in keys) + 2 * max(0, quota - sent)
                    best[quota] = min(best[quota], fee)
        worst = list(map(max, worst, best))
    return worst


def certify(stage, mask, programs):
    bound = lower_bounds(stage, mask)
    prices = probes(stage, mask)

    def visit(tree, possible, used):
        if "act" in tree:
            code = tree["act"]
            if set(tree) != {"act"} or len(code) != 3 or not set(code) <= set("RC?"):
                raise ValueError("invalid terminal")
            for p in possible:
                for choice, pending in zip(code, status(p, mask)):
                    if choice != "?" and (choice == "R") != (pending == "1"):
                        raise ValueError("unsafe terminal")
            return 3 - code.count("?"), 2 * code.count("R")
        key = tree["read"]
        if set(tree) != {"read", "next"} or key in used or key not in prices:
            raise ValueError("bad observation")
        cells = {}
        for p in possible:
            cells.setdefault(answer(p, mask, key), []).append(p)
        if set(cells) != set(tree["next"]):
            raise ValueError("missing or impossible answer")
        results = [visit(tree["next"][a], group, used | {key}) for a, group in cells.items()]
        return min(v for v, _ in results), prices[key] + max(c for _, c in results)

    if set(programs) != {str(i) for i in range(11)}:
        raise ValueError("budget coverage")
    for budget in range(11):
        q = max(i for i, cost in enumerate(bound) if cost <= budget)
        program = programs[str(budget)]
        target = (q, bound[q])
        if ((program["guarantee"], program["cost"]) != target
                or visit(program["tree"], WORLD, set()) != target):
            raise ValueError(("optimality gap", mask, budget, target))
