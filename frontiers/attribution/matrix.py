"""How many off-route observations identify the best no-route coverage?

Rows are hidden routes. Columns are tests. Each diagonal entry is known valid.
An off-diagonal lookup is an extra synthetic sandbox intervention, never part
of the actual decision or its ledger.
"""

from functools import cache
from itertools import combinations

ROUTES = range(4)
EDGES = {
    (r, t): 1 << i
    for i, (r, t) in enumerate((r, t) for r in ROUTES for t in ROUTES if r != t)
}
ALL = (1 << len(EDGES)) - 1

# Each pair of choices automatically covers its two diagonal routes. Each
# other row requires at least one of two additional applicability bits.
PAIRS = tuple(
    tuple(EDGES[r, a] | EDGES[r, b] for r in ROUTES if r not in (a, b))
    for a, b in combinations(ROUTES, 2)
)


def coverage(bits, pair):
    return 2 + sum(bool(bits & row) for row in pair)


@cache
def best(bits):
    return max(coverage(bits, pair) for pair in PAIRS)


def best_fixed_order():
    """Minimize total queries over all fixed permutations with early stops."""
    dp = {ALL: (0, ())}
    for known in reversed(range(ALL)):
        unknown = ALL ^ known
        yes = known
        unresolved = 0
        while True:
            unresolved += int(best(yes) != best(yes | unknown))
            if not yes:
                break
            yes = (yes - 1) & known
        here = unresolved << unknown.bit_count()
        dp[known] = min(
            (here + dp[known | q][0], (q, *dp[known | q][1]))
            for q in EDGES.values()
            if q & unknown
        )
    return dp[0]


def identify(bits, order=None):
    yes = no = 0
    while best(yes) != best(ALL ^ no):
        possible = ALL ^ no
        unknown = possible ^ yes
        if order is None:
            # Try to prove a portfolio attaining the current upper bound.
            # Prefer one already closest to certification.
            pair = max(PAIRS, key=lambda p: (coverage(possible, p), coverage(yes, p)))
            unknown = next(
                row & unknown for row in pair if row & unknown and not row & yes
            )
            query = unknown & -unknown
        else:
            query = order[(yes | no).bit_count()]
        if bits & query:
            yes |= query
        else:
            no |= query
    return best(yes), (yes | no).bit_count()


def compare():
    data, per_matrix = {}, {}
    optimum, order = best_fixed_order()
    for name, sequence in (
        ("fixed", tuple(EDGES.values())),
        ("best_fixed", order),
        ("target", None),
    ):
        counts = []
        for bits in range(ALL + 1):
            identified, n = identify(bits, sequence)
            if best(bits) != identified:
                raise AssertionError("unresolved comparison")
            counts.append(n)
        per_matrix[name] = counts
        data[name] = {
            "mean": round(sum(counts) / len(counts), 6),
            "single": counts[0],
            "portable": counts[-1],
            "worst": max(counts),
            "interventions": sum(counts),
        }
    if data["best_fixed"]["interventions"] != optimum:
        raise AssertionError("fixed-order mismatch")
    gaps = [
        a - b
        for a, b in zip(per_matrix["target"], per_matrix["best_fixed"], strict=True)
    ]
    data["target_vs_best_fixed"] = {
        "more": sum(x > 0 for x in gaps),
        "fewer": sum(x < 0 for x in gaps),
        "worst_extra": max(gaps),
    }
    return {"matrices": ALL + 1, "initial_bounds": [best(0), best(ALL)], **data}
