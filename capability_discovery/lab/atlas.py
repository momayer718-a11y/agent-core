"""Choose a pass once, then optimize a worst-case adaptive price inquiry."""

from collections import defaultdict
from functools import cache


def solve(job, call):
    items = job["items"]
    positions = {name: j for j, name in enumerate(items)}
    rows = tuple(dict.fromkeys(map(tuple, job["offers"])))
    payload = {key: job[key] for key in ("desk", "items", "offers", "fees")}
    witness = call("c15942ae50", payload)["tree"]

    # Only the desk's cancellations are binding. Reuse them under every pass.
    def cancellation(row):
        node = witness
        while "ask" in node:
            value = row[positions[node["ask"]]]
            node = node["branches"][str(value)]
        return tuple(sorted(node["cancel"]))

    labels = tuple(map(cancellation, rows))
    root = tuple(range(len(rows)))

    @cache
    def splits(state):
        """Return the informative partitions, shared across fee schedules."""
        result = []
        for j in range(len(items)):
            groups = defaultdict(list)
            for i in state:
                groups[rows[i][j]].append(i)
            if len(groups) > 1:
                children = tuple((k, tuple(v)) for k, v in sorted(groups.items()))
                result.append((j, children))
        return tuple(result)

    @cache
    def plan(state, fees):
        if all(labels[i] == labels[state[0]] for i in state):
            return 0, None
        return min(
            (fees[j] + max(plan(child, fees)[0] for _, child in children), j)
            for j, children in splits(state)
        )

    # Ties use the original indices, with -1 before every pass.
    options = [(0, tuple(job["fees"]))]
    options.extend((p["upfront"], tuple(p["fees"])) for p in job.get("passes", []))
    worst, choice = min(
        (upfront + plan(root, fees)[0], index)
        for index, (upfront, fees) in enumerate(options, start=-1)
    )
    chosen_fees = options[choice + 1][1]

    def emit(state):
        _, j = plan(state, chosen_fees)
        if j is None:
            return {"cancel": list(labels[state[0]])}
        children = next(parts for col, parts in splits(state) if col == j)
        return {
            "ask": items[j],
            "branches": {str(k): emit(child) for k, child in children},
        }

    return {"choice": choice, "worst": worst, "tree": emit(root)}
