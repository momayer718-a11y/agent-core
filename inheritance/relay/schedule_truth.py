"""Independent fourth-generation scorer. Enumerate exit times, not planner calls."""

from itertools import product
from random import Random

from .evidence import Goal
from .worlds import World


def commitment():
    # Solo east wants A and solo west wants C. Two halls want B.
    return World(Goal(tuple("ABC"), (3, 4, 3), 0, ("east", "west"), 1), ((3,), (6,)))


def schedules(count=72, seed=45027):
    rng = Random(seed)
    for i in range(count):
        n = rng.randint(0, 7)
        v = rng.randint(1, 4)
        halls = tuple("WXYZ"[:v])
        labels = list(("Q", "K", "🪕", "R", "二", "é", "é")[:n])
        rng.shuffle(labels)
        values = tuple(rng.randint(1, 7) if i % 4 else 1 for _ in labels)
        protected = sum(1 << j for j in range(n) if rng.random() < 0.22)
        goal = Goal(tuple(labels), values, protected, halls, rng.randint(1, v))
        # Generate arbitrary monotone rules, including empty and overlapping ones.
        edges = tuple(
            tuple(rng.randint(1, goal.full) for _ in range(rng.randint(0, 4)))
            if n
            else ()
            for _ in halls
        )
        yield World(goal, edges)


def score(world):
    g = world.goal
    upper = len(g.venues)
    options = [i for i in range(len(g.items)) if not g.protected >> i & 1]
    if len(options) > 8 or upper > 5:
        raise ValueError("small exhaustive referee only")
    feasible = {}
    for removed in range(g.full + 1):
        if g.protected & removed:
            continue
        # This implementation never calls world.read or a single-tour solver.
        count = sum(all(removed & e for e in obstacles) for obstacles in world.edges)
        cast = tuple(sorted(x for i, x in enumerate(g.items) if removed >> i & 1))
        price = sum(x for i, x in enumerate(g.values) if removed >> i & 1)
        feasible[removed] = (count, price, cast)
    last = max(v[0] for v in feasible.values())
    targets = range(g.k, last + 1)
    first = max(g.k, last + 1) if last < upper else None
    best = [
        min(price for count, price, _ in feasible.values() if count >= target)
        for target in targets
    ]
    answer = {
        "first_impossible": first,
        "peak_regret": None,
        "total_regret": None,
        "steps": [],
    }
    if not best:
        return answer
    winner = None
    for exits in product(range(len(best) + 1), repeat=len(options)):
        cancelled = 0
        excess = []
        chain = []
        for t, target in enumerate(targets):
            cancelled |= sum(1 << i for j, i in enumerate(options) if exits[j] == t)
            capacity, cost, names = feasible[cancelled]
            if capacity < target:
                break
            excess.append(cost - best[t])
            chain.append(names)
        else:
            key = (max(excess), sum(excess), tuple(chain))
            if winner is None or key < winner:
                winner = key
                answer = {
                    "first_impossible": first,
                    "peak_regret": key[0],
                    "total_regret": key[1],
                    "steps": [
                        {
                            "k": m,
                            "cancel": list(chain[j]),
                            "independent_loss": best[j],
                            "loss": best[j] + excess[j],
                            "regret": excess[j],
                        }
                        for j, m in enumerate(targets)
                    ],
                }
    if winner is None:
        raise AssertionError("maximum feasible prefix must have a constant schedule")
    return answer
