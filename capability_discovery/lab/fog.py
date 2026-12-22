"""Minimize the worst total charge using one binding desk response."""

from functools import cache

DESK_TREE = "be6dddbe5d"


def solve(job, call):
    items = job["items"]
    index = {name: i for i, name in enumerate(items)}
    payload = {key: job[key] for key in ("desk", "items", "offers", "fees")}
    reference = call(DESK_TREE, payload)["tree"]

    # The desk binds only the cancellations. Replaying its tree is free here:
    # the quoted rows are already known, and none is assumed to be the true row.
    def label(row):
        node = reference
        while "ask" in node:
            answer = row[index[node["ask"]]]
            node = node["branches"][str(answer)]
        return tuple(sorted(node["cancel"]))

    rows = tuple(dict.fromkeys(map(tuple, job["offers"])))
    labels = tuple(map(label, rows))
    initial = tuple(range(len(rows)))
    plans = [{"upfront": 0, "fees": job["fees"]}, *job.get("passes", [])]

    @cache
    def splits(state):
        """All informative questions, shared across price plans."""
        result = {}
        for column in range(len(items)):
            groups = {}
            for r in state:
                groups.setdefault(rows[r][column], []).append(r)
            if len(groups) > 1:
                result[column] = {str(k): tuple(v) for k, v in sorted(groups.items())}
        return result

    @cache
    def best(plan, state):
        """Worst further charge and first question under one fixed plan."""
        if all(labels[r] == labels[state[0]] for r in state):
            return 0, None
        fees = plans[plan]["fees"]
        return min(
            (
                fees[column] + max(best(plan, group)[0] for group in branches.values()),
                column,
            )
            for column, branches in splits(state).items()
        )

    worst, chosen = min(
        (p["upfront"] + best(i, initial)[0], i) for i, p in enumerate(plans)
    )

    def build(state):
        _, column = best(chosen, state)
        if column is None:
            return {"cancel": list(labels[state[0]])}
        return {
            "ask": items[column],
            "branches": {
                value: build(group) for value, group in splits(state)[column].items()
            },
        }

    return {"choice": chosen - 1, "worst": worst, "tree": build(initial)}
