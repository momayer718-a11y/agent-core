"""Post hoc information limits. No result is sent to the online observer."""

from collections import Counter
from itertools import product
from pathlib import Path

from files import table, read


def variable():
    """Zero means idle, a positive digit denotes a hidden delay for one take."""
    for n in range(7):
        for digits in product(range(5), repeat=n):
            code = "".join(map(str, digits)) or "-"
            outside = []
            estimate = 0
            use = clear = amount = ""
            failed = "-"
            for t, delay in enumerate(digits):
                if delay and len(outside) == 3:
                    failed = t + 1
                    break
                if delay:
                    outside.append(t + delay)
                    estimate = min(3, estimate + 1)
                use += "A" if delay else "."
                returned = outside.count(t)
                outside = [d for d in outside if d > t]
                emptied = returned > 0 and not outside
                clear += str(int(emptied))
                amount += str(returned if outside else 0)
                if emptied:
                    estimate = 0
                elif returned:
                    estimate -= 1
            # Keep the failed words too. A failed prefix is not an endpoint.
            legal = failed == "-"
            yield dict(code=code, prior_error=failed, use=use, clear=clear, amount=amount,
                       busy=len(outside) if legal else "-", estimate=estimate if legal else "-")


def key(query, history, t):
    return (query,) + tuple(channel[:t] for channel in history)


def panel(swap, pulse):
    streams = [read(Path(f"hold_{name}.csv").read_bytes()) for name in ("at", "seen", "added")]
    for at, seen, added in zip(*streams, strict=True):
        if at["case"] != seen["case"] or at["case"] != added["case"]:
            raise ValueError("unaligned deployment")
        if seen["change"] == "swap" and not swap:
            continue
        label = at["case"].zfill(5)
        history = at["requests"], seen["visible"], seen["clear"]
        if pulse:
            history += (seen["motion"],)
        for t, q in enumerate(at["requests"]):
            wrong = at["old"][t] != seen["visible"][t]
            current = key(q, history, t)
            previous = key(q, history, t - 1) if wrong and t else None
            flag = 1 << "ABC".index(q)
            predicted = tuple(bool(int(added[m][t]) & flag)
                              for m in ("inventory", "until_move", "until_empty"))
            yield label, current, previous, wrong, predicted
            if wrong:
                break


def single(data, sensor):
    for row in read(data):
        if row["prior_error"] != "-":
            continue
        history = row["use"], row["clear"]
        if sensor == "pulse":
            history += (row["amount"].replace("2", "1"),)
        if sensor == "count":
            history += (row["amount"],)
        t = len(history[0])
        wrong = row["busy"] == "3"
        previous = key("A", history, t - 1) if wrong and t else None
        yield row["code"], key("A", history, t), previous, wrong, (row["estimate"] == "3",)


def bounds(world, sensor, points, policies, cases, excluded):
    # A cell is an outlet in the list for an observable prefix.
    forced = Counter()
    more = set()
    first = {}
    impossible = 0
    for label, now, previous, error, _ in points():
        if error:
            forced[now] += 1
            first[now] = min(label, first.get(now, label))
            if previous is None:
                impossible += 1
            else:
                more.add(previous)
    mixed = set()
    witness = None
    total = correct = cost = ahead = 0
    misses, expenses = Counter(), Counter()
    for label, now, previous, error, predicted in points():
        total += 1
        for policy, stop in zip(policies, predicted, strict=True):
            misses[policy] += int(error and not stop)
            expenses[policy] += int(not error and stop)
        if error:
            continue
        correct += 1
        if now in forced:
            cost += 1
            mixed.add(now)
            pair = (len(now[1]), label, first[now])
            if witness is None or pair < witness:
                witness = pair
        if now in forced or now in more:
            ahead += 1
    t, good, bad = witness if witness else ("-", "-", "-")
    row = dict(world=world, sensor=sensor, cases=cases, prior_error=excluded, opportunities=total,
               correct=correct, first=total-correct, forced_cells=len(forced), mixed_cells=len(mixed),
               mixed_first=sum(forced[k] for k in mixed), min_cost=cost, impossible=impossible,
               min_cost_one=ahead if not impossible else "-", prior_ticks=t, good=good, bad=bad)
    # These comparisons use a partial-return sensor. List them only once.
    controls = [dict(world=world, method=p, missed=misses[p], cost=expenses[p]) for p in policies]
    return row, controls if sensor == "pulse" else []


def compute():
    data = table(variable())
    failed = sum(r["prior_error"] != "-" for r in read(data))
    result = []
    compare = []
    for include, world in [(False, "orders"), (True, "with_swap")]:
        for pulse, sensor in [(False, "clear"), (True, "pulse")]:
            row, controls = bounds(world, sensor, lambda: panel(include, pulse),
                                   ("inventory", "until_move", "until_empty"),
                                   48384 if include else 42336, 0)
            result.append(row)
            compare.extend(controls)
    for sensor in ("clear", "pulse", "count"):
        row, controls = bounds("variable", sensor, lambda: single(data, sensor), ("inventory",),
                               19531, failed)
        result.append(row)
        compare.extend(controls)
    return {"variable.csv": data, "frontier.csv": table(result), "controls.csv": table(compare)}
