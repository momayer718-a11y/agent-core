"""Read-only closed-form audit and paired mechanical continuations."""
from itertools import product

PATHS = tuple("".join(p) for p in product("TO", repeat=3))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def prices(initial, history):
    return [max(4, x - 2 * history.count(a)) for x, a in zip(initial, "TO")]


def walk(initial, path, write=True):
    require(path in PATHS, "invalid route")
    states = [prices(initial, path[:k] if write else "") for k in range(4)]
    costs = [states[k]["TO".index(a)] for k, a in enumerate(path)]
    return dict(path=path, states=states, costs=costs, total=sum(costs))


def best(initial):
    return min(walk(initial, path)["total"] for path in PATHS)


def advantage(state):
    return state[1] - state[0]


def follower(initial, sides):
    path = ""
    for _ in range(3):
        t, o = prices(initial, path)
        path += "T" if t < o or (t == o and sides[0] == "东") else "O"
    run = walk(initial, path)
    run["loss"] = run["total"] - best(initial)
    return run


def replay(row, spec):
    initial = spec["initial"]
    path = row["path"]
    run = walk(initial, path)
    require(run["costs"] == row["cost"], "paid cost")
    require(run["states"][1:] == row["both"], "two-side readings")
    blocked = walk(initial, path, False)
    end = run["states"][-1]
    # W inherits the replay. D creates the same prices from the logged meter alone.
    starts = dict(W=end, B=blocked["states"][-1],
                  R=list(initial), D=list(row["both"][-1]))
    next_runs = {k: follower(v, spec["sides"]) for k, v in starts.items()}
    require(next_runs["W"] == next_runs["D"], "direct state")
    require(next_runs["B"] == next_runs["R"], "reset")
    return dict(slot=row["slot"], total=run["total"], loss=run["total"] - best(initial),
                unseen="".join(a for a in "TO" if a not in path),
                advantages=list(map(advantage, run["states"])),
                delta=advantage(end) - advantage(blocked["states"][-1]),
                blocked=blocked, follow=next_runs,
                combined=run["total"] + next_runs["W"]["total"])


def reference(initial):
    ends = [advantage(walk(initial, p)["states"][-1]) for p in PATHS]
    diffs = [x - y for x in ends for y in ends]
    return dict(advantages=dict(zip(PATHS, ends)), strict=sum(x > 0 for x in ends),
                differences={str(d): diffs.count(d) for d in sorted(set(diffs))})
