"""Two host-authored controls, not supplied to the independent inventors."""

from itertools import combinations, product


def pairs(items, ask):
    plan = [(i,) for i in items] + list(combinations(items, 2))
    found = []
    for start in range(0, len(plan), 32):
        group = plan[start : start + 32]
        for row, conflict in zip(group, ask(group), strict=True):
            if conflict and not any(set(x) <= set(row) for x in found):
                found.append(row)
    return found


def sequential(items, ask):
    # Try deleting one item at a time. Reconsider every remaining schedule
    # excluding one element from each conflict. No knowledge of future cases.
    memo = {(): False}

    def fails(row):
        if row not in memo:
            memo[row] = ask([row])[0]
        return memo[row]

    found = []
    while True:
        for exclude in product(*found):
            row = tuple(k for k in items if k not in exclude)
            if fails(row):
                for k in row:
                    shorter = tuple(m for m in row if m != k)
                    if fails(shorter):
                        row = shorter
                found.append(row)
                break
        else:
            return found
