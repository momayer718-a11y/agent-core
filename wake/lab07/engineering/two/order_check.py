"""Check individual transitions and waiting costs without frontier or orders."""

from itertools import combinations, permutations
import json


def subsets(values):
    for k in range(len(values) + 1):
        yield from combinations(values, k)


def minima(cones, missing):
    return {v for v in missing if cones[v] & missing == {v}}


def total_wait(causes, order):
    # For each item, count how many completed steps precede the last
    # prerequisite clearance. An uncleared issue contributes every step.
    index = {r: i for i, r in enumerate(order)}
    return sum(max((index.get(v, len(order)) for v in problems), default=0)
               for problems in causes.values())


def verify_case(cones, initial, count):
    roots = minima(cones, initial)
    causes = {k: scope & initial for k, scope in cones.items()}
    exposed = {k: local & roots for k, local in causes.items()}
    count["cases"] += 1
    count["choices"] += len(roots) > 1
    gains = {}
    for r in roots:
        later = minima(cones, initial - {r})
        new = later - roots
        private = {v for v, visible in exposed.items() if visible == {r}}
        shared = {v for v, visible in exposed.items() if r in visible and len(visible) > 1}
        released = {v for v, local in causes.items() if local == {r}}
        revealed = {v for v, ancestors in cones.items() if ancestors & new}
        if not (new <= private and released == private - revealed and
                (len(private) > len(released)) == bool(new)):
            raise AssertionError((cones, initial, r))
        gains[r] = len(released)
        count["first_trials"] += 1
        count["new_root"] += bool(new)
        count["more_roots"] += len(later) > len(roots)
        count["exclusive_over"] += len(private) > len(released)
        count["coverage_over"] += len(private | shared) > len(released)
        count["shared_also_shows_new_root"] += bool(shared & revealed)
        count["unreleased_private_items"] += len(private - released)
    costs = {order: total_wait(causes, order) for order in permutations(sorted(roots))}
    count["orders"] += len(costs)
    count["varying_wait"] += len(set(costs.values())) > 1

    for rule in ("coverage", "exclusive"):
        pending = set(roots)
        left = set(initial)
        order = []
        while pending:
            active = minima(cones, left)
            if rule == "coverage":
                weights = {r: sum(r in scope for scope in cones.values()) for r in pending}
            else:
                weights = {r: sum(scope & active == {r} for scope in cones.values()) for r in pending}
            r = min(pending, key=lambda v: (-weights[v], v))
            order.append(r)
            pending.remove(r)
            left.remove(r)
        count[rule + "_first_loss"] += gains[order[0]] < max(gains.values())
        count[rule + "_wait_loss"] += costs[tuple(order)] > min(costs.values())


def measure(record):
    counts = {mode: dict.fromkeys(stats, 0) for mode, stats in record["nonempty"].items()}
    for values in counts.values():
        values.update(shared_also_shows_new_root=0, unreleased_private_items=0)
    graph_count = 0
    for n in range(1, 6):
        nodes = range(n)
        for edges in subsets(tuple(combinations(nodes, 2))):
            graph_count += 1
            cones = {i: {i} for i in nodes}
            for target in nodes:
                for source, dest in edges:
                    if dest == target:
                        cones[target].update(cones[source])
            for subset in subsets(nodes):
                if subset:
                    missing = set(subset)
                    mode = "visible" if minima(cones, missing) == missing else "hidden"
                    verify_case(cones, missing, counts[mode])
    if graph_count != record["graphs"] or record["empty_no_action"] != graph_count:
        raise AssertionError("graph census")
    for mode, original in record["nonempty"].items():
        for key, value in original.items():
            if value != counts[mode][key]:
                raise AssertionError((mode, key, value, counts[mode][key]))

    for row in record["three_sources"]:
        for order, cost in row["waits"].items():
            expected = 3 + row["p"] * order.index("a") + row["q"] * max(order.index("b"), order.index("c"))
            if cost != expected:
                raise AssertionError((row, order))
    return counts


if __name__ == "__main__":
    from pathlib import Path
    stored = json.loads(Path(__file__).with_name("orders.json").read_bytes())
    print(json.dumps(measure(stored), indent=2, sort_keys=True))
