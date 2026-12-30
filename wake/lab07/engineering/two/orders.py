"""Fixed local problems, every order of clearing the original roots."""

from itertools import permutations, product
import json
from math import factorial

from frontier import locate


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def graphs(n):
    labels = "abcde"[:n]
    for masks in product(*(range(1 << i) for i in range(n))):
        yield {key: [v for j, v in enumerate(labels) if m & (1 << j)]
               for key, m in zip(labels, masks)}


def roots(view):
    return tuple(k for k, causes in view.items() if causes == [k])


def blocked(view):
    return {k for k, causes in view.items() if causes}


def score(view, key, exclusive):
    if exclusive:
        return sum(causes == [key] for causes in view.values())
    return sum(key in causes for causes in view.values())


def greedy(graph, missing, initial, exclusive):
    pending = set(initial)
    left = list(missing)
    order = []
    while pending:
        view = locate(graph, left)
        key = min(pending, key=lambda k: (-score(view, k, exclusive), k))
        left.remove(key)
        pending.remove(key)
        order.append(key)
    return tuple(order)


def run(graph, missing, order, expected):
    left = list(missing)
    view = locate(graph, left)
    waits = []
    for key in order:
        require(view[key] == [key], "initial root no longer eligible")
        left.remove(key)
        new = locate(graph, left)
        require(blocked(new) < blocked(view), "blocked set failed to shrink")
        waits.append(len(blocked(new)))
        view = new
    require(view == expected, "order-dependent terminal view")
    return sum(waits)


def counters():
    return dict(cases=0, choices=0, first_trials=0, new_root=0, more_roots=0,
                coverage_over=0, exclusive_over=0, orders=0, varying_wait=0,
                coverage_first_loss=0, exclusive_first_loss=0,
                coverage_wait_loss=0, exclusive_wait_loss=0)


def analyze(graph, missing, totals, examples):
    initial_view = locate(graph, missing)
    initial = roots(initial_view)
    is_hidden = len(initial) < len(missing)
    count = totals["hidden" if is_hidden else "visible"]
    count["cases"] += 1
    count["choices"] += len(initial) >= 2
    final = locate(graph, sorted(set(missing) - set(initial), reverse=True))
    gains = {}

    for key in initial:
        left = [k for k in missing if k != key]
        updated = locate(graph, left)
        released = blocked(initial_view) - blocked(updated)
        private = {v for v, causes in initial_view.items() if causes == [key]}
        require(key in released and released <= private, "one-step bound")
        require(is_hidden or released == private, "visible-only identity")
        gains[key] = len(released)
        count["first_trials"] += 1
        count["coverage_over"] += score(initial_view, key, False) > len(released)
        count["exclusive_over"] += len(private) > len(released)
        count["new_root"] += bool(set(roots(updated)) - set(initial))
        if len(roots(updated)) > len(initial):
            count["more_roots"] += 1
            examples.setdefault("more_roots", dict(graph=graph, missing=missing, clear=key,
                                                    before=initial_view, after=updated))

    waits = {order: run(graph, missing, order, final) for order in permutations(initial)}
    require(len(waits) == factorial(len(initial)), "order count")
    count["orders"] += len(waits)
    count["varying_wait"] += len(set(waits.values())) > 1
    if len(initial) < 2:
        return
    for rule in ("coverage", "exclusive"):
        order = greedy(graph, missing, initial, rule == "exclusive")
        losses = {"first": gains[order[0]] < max(gains.values()), "wait": waits[order] > min(waits.values())}
        for metric, loss in losses.items():
            counter = rule + "_" + metric + "_loss"
            count[counter] += loss
            if loss:
                name = counter + ("_hidden" if is_hidden else "_visible")
                examples.setdefault(name, dict(graph=graph, missing=missing, gains=gains,
                                                policy="".join(order), best_wait=min(waits.values()),
                                                policy_wait=waits[order]))


def three_sources():
    rows = []
    for p in range(1, 5):
        for q in range(11):
            graph = {"a": [], "b": [], "c": []}
            graph.update({f"u{i}": ["a"] for i in range(p)})
            graph.update({f"v{i}": ["b", "c"] for i in range(q)})
            initial = list("abc")
            final = {k: [] for k in graph}
            waits = {"".join(o): run(graph, initial, o, final) for o in permutations(initial)}
            require(greedy(graph, initial, initial, True) == tuple("abc"), "first gain")
            require(waits["abc"] - waits["bca"] == q - 2 * p, "crossover")
            require(min(waits.values()) == min(waits["abc"], waits["bca"]), "optimum")
            rows.append(dict(p=p, q=q, waits=waits))
    return rows


def measure():
    totals = {"hidden": counters(), "visible": counters()}
    examples = {}
    graph_count = 0
    for n in range(1, 6):
        for graph in graphs(n):
            graph_count += 1
            for bits in product((False, True), repeat=n):
                missing = [key for key, bit in zip(graph, bits) if bit]
                if missing:
                    analyze(graph, missing, totals, examples)
                else:
                    require(run(graph, [], (), {k: [] for k in graph}) == 0, "empty case")
    require(graph_count == sum(2 ** (n * (n - 1) // 2) for n in range(1, 6)), "graph count")
    require(sum(r["cases"] for r in totals.values()) ==
            sum((2 ** n - 1) * 2 ** (n * (n - 1) // 2) for n in range(1, 6)), "case count")
    return dict(graphs=graph_count, empty_no_action=graph_count, nonempty=totals,
                first_examples=examples, three_sources=three_sources())


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2, sort_keys=True))
