"""Independent enumeration by feasible service sets, without graph traversal."""

from itertools import permutations, product
import json
from math import comb

from exposure import affected


def check(ok, label):
    if not ok:
        raise AssertionError(label)


def families(pool):
    groups = [g for g in range(1, pool + 1) if g & pool == g]
    return [tuple(g for i, g in enumerate(groups) if mask & (1 << i))
            for mask in range(1 << len(groups))]


def all_plans(n, options):
    # Construct all possible edge sets in each topological order and deduplicate.
    unique = set()
    for order in permutations(range(n)):
        previous = 0
        rows = [None] * n
        for i in order:
            rows[i] = options[previous]
            previous |= 1 << i
        unique.update(product(*rows))
    return unique


def viable_sets(plan):
    # A viable subset can operate internally using only its own members.
    # Intersecting none of the suspect IDs makes it an admissible witness.
    return [s for s in range(1 << len(plan))
            if all(not s & (1 << i) or not row or any(g & s == g for g in row)
                   for i, row in enumerate(plan))]


def lost(feasible, suspect, universe):
    possible = 0
    for subset in feasible:
        if not subset & suspect:
            possible |= subset
    return universe ^ possible


def census(n, count):
    labels = ("z", "A", "b.2", "0")[:n]
    masks = range(1 << n)
    full = len(masks) - 1
    bits = [1 << i for i in range(n)]
    members = [[key for key, b in zip(labels, bits) if mask & b] for mask in masks]
    expected = [sorted(v) for v in members]
    options = {p: families(p) for p in range(full)}
    plans = all_plans(n, options)
    check(len(plans) == count, "acyclic count")

    def as_dict(rows):
        return {k: [members[g] for g in row] for k, row in zip(labels, rows)}

    rejected = 0
    if n <= 3:
        for plan in product(*(options[full ^ b] for b in bits)):
            if plan in plans:
                continue
            try:
                affected(as_dict(plan), [])
            except ValueError:
                rejected += 1
            else:
                raise AssertionError(("cycle", plan))
        check(rejected + count == (2 ** (2 ** (n - 1) - 1)) ** n, "cycle count")

    tested = excess = missed = synergy = 0
    for plan in plans:
        graph = as_dict(plan)
        truth = viable_sets(plan)
        merged = [sum(b for b in bits if any(g & b for g in row)) for row in plan]
        strict = viable_sets([(mask,) if mask else () for mask in merged])
        loose = viable_sets([tuple(b for b in bits if b & mask) for mask in merged])
        singles = [lost(truth, b, full) for b in bits]
        for suspect in masks:
            answer = lost(truth, suspect, full)
            actual = affected(graph, members[suspect])
            if actual != expected[answer]:
                raise AssertionError((graph, members[suspect], expected[answer], actual))
            over = lost(strict, suspect, full)
            under = lost(loose, suspect, full)
            check(not answer & ~over and not under & ~answer, "control directions")
            alone = 0
            for b, effect in zip(bits, singles):
                if suspect & b:
                    alone |= effect
            tested += 1
            excess += over != answer
            missed += under != answer
            synergy += alone != answer
    check(tested == count * 2 ** n, "snapshot count")
    return dict(nodes=n, plans=count, cycles_checked=rejected, snapshots=tested,
                all_required_over=excess, any_member_under=missed, union_of_singletons_under=synergy)


def stress():
    keys = [str(i) for i in range(100_000)]
    chain = {a: [[b]] for a, b in zip(keys, keys[1:])}
    chain[keys[-1]] = []
    check(affected(chain, keys[-1:]) == sorted(keys), "long chain")
    chain["leaf"] = []
    chain[keys[-1]] = [["leaf"], [keys[0]]]
    try:
        affected(chain, [])
    except ValueError:
        pass
    else:
        raise AssertionError("cycle behind live alternative")
    width = 20_000
    sources = keys[:width]
    graph = {k: [] for k in sources}
    graph.update(any_one=[[k] for k in sources], need_all=[sources])
    check(affected(graph, ["0"]) == ["0", "need_all"], "one suspected")
    check(affected(graph, sources) == sorted(graph), "all suspected")
    return dict(chain=len(keys), cycle_with_bypass_rejected=True, width=width)


def measure():
    # Inclusion-exclusion on sets of k items that nobody else uses.
    counts = [1]
    rows = []
    for n in range(1, 5):
        counts.append(sum((-1) ** (k + 1) * comb(n, k) * 2 ** (k * (2 ** (n - k) - 1))
                          * counts[n - k] for k in range(1, n + 1)))
        rows.append(census(n, counts[n]))
    return dict(census=rows, stress=stress())


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2, sort_keys=True))
