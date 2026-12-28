"""Minimax verification policy for a fixed desk and a single upfront choice."""

from functools import cache


def solve(job, call):
    items = job["items"]
    columns = {item: i for i, item in enumerate(items)}
    offers = tuple(dict.fromkeys(map(tuple, job["offers"])))
    root = tuple(range(len(offers)))

    # Only the desk's leaves are authoritative. Recover each offer's label
    # without trusting its suggested query order or its reported cost.
    payload = {key: job[key] for key in ("desk", "items", "offers", "fees")}
    desk_tree = call("c15942ae50", payload)["tree"]

    def cancellations(row):
        node = desk_tree
        while "ask" in node:
            value = row[columns[node["ask"]]]
            node = node["branches"][str(value)]
        return tuple(sorted(node["cancel"]))

    labels = tuple(map(cancellations, offers))

    @cache
    def splits(state):
        label = labels[state[0]]
        if all(labels[k] == label for k in state):
            return ()
        options = []
        for i in range(len(items)):
            groups = {}
            for k in state:
                groups.setdefault(offers[k][i], []).append(k)
            if len(groups) > 1:
                children = tuple((v, tuple(groups[v])) for v in sorted(groups))
                options.append((i, children))
        return tuple(options)

    @cache
    def best(state, fees):
        # With the fees fixed, only the still possible offers affect the
        # future. Every informative question strictly shrinks that set.
        options = splits(state)
        if not options:
            return 0, None
        return min(
            (fees[i] + max(best(child, fees)[0] for _, child in children), i)
            for i, children in options
        )

    plans = [{"upfront": 0, "fees": job["fees"]}, *job.get("passes", [])]
    worst, choice, fees = min(
        (plan["upfront"] + best(root, tuple(plan["fees"]))[0], j, tuple(plan["fees"]))
        for j, plan in enumerate(plans, start=-1)
    )

    def build(state):
        _, i = best(state, fees)
        if i is None:
            return {"cancel": list(labels[state[0]])}
        children = dict(splits(state))[i]
        return {
            "ask": items[i],
            "branches": {str(v): build(child) for v, child in children},
        }

    return {"choice": choice, "worst": worst, "tree": build(root)}
