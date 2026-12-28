"""What if one seat committed an individually optimal allocation first?"""

from copy import deepcopy

from .oracle import best, evaluate
from .orders import total


def restricted(doc, sites):
    rows = {key: r for key, r in doc["orders"].items() if r["site"] in sites}
    return {
        "stock": dict(doc["stock"]),
        "orders": deepcopy(rows),
        "links": [l for l in doc.get("links", []) if l[0] in rows and l[1] in rows],
    }


def completions(doc, first):
    local = restricted(doc, first)
    target = best(local)[0]
    rows = sorted(local["orders"].items())
    parts = []
    ceiling = [0] * (len(rows) + 1)
    for i in reversed(range(len(rows))):
        ceiling[i] = ceiling[i + 1] + max(
            0, *(m["points"] for m in rows[i][1]["modes"].values())
        )

    def search(i, now, used, partial):
        if i == len(rows):
            if now == target:
                parts.append(dict(partial))
            return
        key, order = rows[i]
        if (
            now
            + ceiling[i]
            + sum(max(0, d) for x, y, d in local["links"] if max(x, y) >= key)
            < target
        ):
            return
        search(i + 1, now, used, partial)
        change = sum(
            d
            for a, b, d in local["links"]
            if (a == key and b in partial) or (b == key and a in partial)
        )
        for name, m in order["modes"].items():
            updated = used.copy()
            for k, qty in m["use"].items():
                updated[k] += qty
            if all(qty <= local["stock"][k] for k, qty in updated.items()):
                partial[key] = name
                search(i + 1, now + m["points"] + change, updated, partial)
                del partial[key]

    search(0, 0, {key: 0 for key in local["stock"]}, {})
    return parts


def response(doc, sites, partial):
    """Optimal performance for the other seat once the first publication is locked."""
    follow = restricted(doc, {o["site"] for o in doc["orders"].values()} - set(sites))
    realized, follow["stock"] = total(doc, partial)
    for x, y, delta in doc.get("links", []):
        for committed, pending in [(x, y), (y, x)]:
            if committed in partial and pending in follow["orders"]:
                for mode in follow["orders"][pending]["modes"].values():
                    mode["points"] += delta
    gain, best_plan = best(follow)
    if evaluate(doc, {**partial, **best_plan}) != gain + realized:
        raise AssertionError("greedy response accounting error")
    return gain + realized


def compare(doc, sites, actual):
    own = restricted(doc, sites)
    committed = {k: v for k, v in actual.items() if k in own["orders"]}
    initial = completions(doc, sites)
    values = [response(doc, sites, plan) for plan in initial]
    return {
        "personal_best": best(own)[0],
        "personal_actual": evaluate(own, committed),
        "personal_ties": len(initial),
        "first_then_optimal": [min(values), max(values)],
        "upper_after_actual": response(doc, sites, committed),
    }
