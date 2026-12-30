"""Restore checks by grouping completions by their revealed values, not hitting sets."""

from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
import json

from audit_routes import loss_sets, read, rule_table, setup, truths


def chain_cells(n, request):
    jobs = setup(n)[0]
    a, b = request
    allowed = 0
    for i, drop in enumerate(jobs):
        reached = {a}
        for _ in range(n):
            for word in jobs:
                if word != drop and reached.intersection(word):
                    reached.update(word)
        if b not in reached:
            for k in range(n-1):
                allowed |= 1 << (i*(n-1)+k)
    return allowed


def separate(available, bad, good):
    indices = [i for i in range(available.bit_length()) if available >> i & 1]
    for size in range(1, len(indices)+1):
        for pick in combinations(indices, size):
            test = sum(1 << k for k in pick)
            hidden_records = {x & test for x in bad}
            if all((x & test) not in hidden_records for x in good):
                return test
    raise ValueError("unseparated histories")


def check_bounds(n):
    least_new, least_cheaper = set(), set()
    for rule, answers in rule_table(n).values():
        uncertain = (rule[3] ^ rule[4]).bit_count()
        for old, new in zip(answers[3], answers[4], strict=True):
            if not old and new:
                assert uncertain >= 2
                least_new.add(uncertain)
            if old and new and new.bit_count() < old.bit_count():
                assert uncertain >= 3
                least_cheaper.add(uncertain)
    return min(least_new, default=None), min(least_cheaper, default=None)


def run(n, results):
    data = truths(n)
    requests = setup(n)[1]
    allowed = [chain_cells(n, q) for q in requests]
    masks = loss_sets(n)
    prices = Counter()
    checked = totals = 0
    witnesses = json.loads(Path(f"restore{n}.json").read_text(encoding="utf-8"))
    best_order = {}
    previous = set()
    for row in read(f"restore{n}.csv"):
        m = int(row["missing"])
        assert m not in previous and masks[m] == row["loss"]
        previous.add(m)
        groups = defaultdict(list)
        for x, destinations in data.values():
            groups[x & ~m].append((x, destinations))
        assert len(groups) == int(row["histories"])
        counts = Counter()
        for visible, records in groups.items():
            for j, question in enumerate(requests):
                pair = tuple(map(int, question))
                for down in range(n-1):
                    counts["trials"] += 1
                    live = ((1 << (n-1))-1) ^ (1 << down)
                    good = sorted(x for x, routes in records if routes[j] & live)
                    if not good:
                        counts["offline"] += 1
                    elif len(good) == len(records):
                        counts["online"] += 1
                    else:
                        counts["ambiguous"] += 1
                        bad = sorted(x for x, routes in records if not routes[j] & live)
                        local = separate(m & allowed[j], bad, good)
                        free = separate(m, bad, good)
                        key = m, visible, pair, down
                        assert results[key] == (local, free), key
                        checked += 1
                        a, b = local.bit_count(), free.bit_count()
                        prices[masks[m], a, b] += 1
                        counts["local_cost"] += a
                        counts["unrestricted_cost"] += b
                        counts["improved"] += int(b < a)
                        counts["uses_outside"] += int(bool(free & ~allowed[j]))
                        for name, include in (("first", True), ("improvement", b < a),
                                              ("outside_one", b == 1 and a > b), ("hardest", True)):
                            order = (-b if name == "hardest" else 0, m.bit_count(), m, visible, j, down)
                            if include and (name not in best_order or order < best_order[name][0]):
                                best_order[name] = (order, {
                                    "missing": m, "visible": visible, "request": list(pair),
                                    "failed": down, "offline": bad, "online": good,
                                    "local": local, "unrestricted": free})
        for key, value in row.items():
            if key not in ("missing", "loss", "histories"):
                assert int(value) == counts[key], (n, m, key, value, counts[key])
        totals += counts["trials"]
    assert previous == set(masks) and checked == len(results)
    for row in read(f"prices{n}.csv"):
        key = row["loss"], int(row["local"]), int(row["unrestricted"])
        assert prices.pop(key) == int(row["cases"])
    assert not prices
    assert witnesses == {name: best_order.get(name, (None, None))[1]
                         for name in ("first", "improvement", "outside_one", "hardest")}
    return totals, checked, check_bounds(n)
