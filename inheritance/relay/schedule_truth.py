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
    # Ground truth never calls world.read, a single-tour solver or the verifier.
    def capacity(removed):
        return sum(
            (venue, world.goal.full ^ removed) in world.exceptions
            or all(removed & edge for edge in rules)
            for venue, rules in zip(world.goal.venues, world.edges, strict=True)
        )

    return _enumerate(world.goal, capacity)


def _enumerate(g, capacity_for):
    upper = len(g.venues)
    options = [i for i in range(len(g.items)) if not g.protected >> i & 1]
    if len(g.items) > 10 or len(options) > 8 or upper > 5:
        raise ValueError("small exhaustive referee only")
    feasible = {}
    for removed in range(g.full + 1):
        if g.protected & removed:
            continue
        count = capacity_for(removed)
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


def bounds(g, rows):
    """Capacity at both extremes of all compatible monotone completions."""
    if len(g.items) > 10 or len(g.venues) > 5 or (g.full ^ g.protected).bit_count() > 8:
        raise OverflowError("exhaustive verifier limit")
    yes = {v: {0} for v in g.venues}
    no = {v: set() for v in g.venues}
    for v, mask, conflict in rows:
        if (
            v not in no
            or type(mask) is not int
            or not 0 <= mask <= g.full
            or type(conflict) is not bool
        ):
            raise ValueError("invalid receipt")
        (no if conflict else yes)[v].add(mask)
    if any(bad & good == bad for v in g.venues for good in yes[v] for bad in no[v]):
        return None

    def low(removed):
        keep = g.full ^ removed
        return sum(any(x & keep == keep for x in vs) for vs in yes.values())

    def high(removed):
        keep = g.full ^ removed
        return sum(not any(x & keep == x for x in vs) for vs in no.values())

    return _enumerate(g, low), _enumerate(g, high)


def judge(g, rows, answer, *, monotone=True):
    from agent_core import dump

    if not monotone:
        return "unsupported"
    try:
        ends = bounds(g, rows)
    except OverflowError:
        return "limit"
    if ends is None:
        return "inconsistent"
    if ends[0] != ends[1]:
        return "unknown"
    return "proved" if dump(ends[0]) == dump(answer) else "wrong"
