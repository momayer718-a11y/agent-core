"""Direct specification oracle independent of the sparse production algorithm."""

from itertools import product


def direct(rows, limit):
    names = sorted(set().union(*(row["active"] for row in rows)))
    result = []
    for name in names:
        for lag in range(limit + 1):
            implied = [False] * lag + [name in row["active"] for row in rows[:len(rows) - lag]]
            if implied == [row["output"] for row in rows]:
                result.append({"resource": name, "lag": lag})
    return result


def check(routes):
    checks = 0
    groups = ([], ["A"], ["B"], ["B", "A"])
    for size in range(1, 6):
        for sequence in product(range(8), repeat=size):
            rows = [{"active": groups[v // 2].copy(), "output": bool(v % 2)} for v in sequence]
            for limit in range(size):
                expected = direct(rows, limit)
                got = routes(rows, limit)
                if expected != got:
                    raise ValueError(("delay mismatch", rows, limit, expected, got))
                checks += 1
    if checks != 181896:
        raise ValueError("missing oracle cases")
    print("exhaustive routes", checks, flush=True)


if __name__ == "__main__":
    from delay import routes

    check(routes)
