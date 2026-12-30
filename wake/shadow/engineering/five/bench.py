"""Offline evaluation and the paired final-decision intervention."""

from collections import Counter, defaultdict
from itertools import product
import csv
import io
import json

import field
import worker

LOG_KEYS = "size plant u v arm x y wait split effect gain joint clean hurt shift net"
FIELDS = ("worlds joint clean clean_joint hurt shift net_down net_down_failed "
          "saved lost late_delta tail_up active different effect gain first_win none").split()


def csv_text(header, lines):
    out = io.StringIO()
    write = csv.writer(out, lineterminator="\n").writerow
    write(header.split())
    for line in lines:
        write(line)
    return out.getvalue()


def nice(blob):
    return json.dumps(blob, indent=2, sort_keys=True) + "\n"


def stats(cost):
    return sum(cost), max(cost), sum(t > 4 for t in cost)


def first(values):
    return next((i for i, truth in enumerate(values, 1) if truth), 0)


def encode(actions):
    return format(sum(x << i for i, x in enumerate(actions)), "x")


def evaluate(reference, actual):
    """Count voluntary delay in full, return an evaluation and first-event times."""
    changes = [[y-x for x, y in zip(stats(a), stats(b))]
               for a, b in zip(reference.elapsed, actual.elapsed)]
    joint = all(t < 0 and w <= 0 and l <= 0 for t, w, l in changes)
    harmed = any(v > 0 for row in changes for v in row)
    net = -sum(t for t, _, _ in changes)
    transfer = net == 0 and changes[0][0] != 0
    delta = [tuple(y-x for x, y in zip(old, new))
             for old, new in zip(reference.elapsed, actual.elapsed)]
    lost = sum(max(0, x) for row in delta for x in row)
    saved = sum(max(0, -x) for row in delta for x in row)
    if saved-lost != net:
        raise ValueError("inconsistent elapsed totals")
    wait = first(a or b for a, b in zip(*actual.actions))
    split = first(a != b for a, b in zip(*actual.actions))
    effect = first(a or b for a, b in zip(*delta))
    gain = first(a < 0 or b < 0 for a, b in zip(*delta))
    counts = dict(worlds=1, joint=joint, clean=not lost, clean_joint=not lost and joint,
                  hurt=harmed, shift=transfer, net_down=net > 0,
                  net_down_failed=net > 0 and not joint, saved=saved, lost=lost,
                  late_delta=sum(row[2] for row in changes),
                  tail_up=any(row[1] > 0 for row in changes), active=bool(wait),
                  different=bool(split), effect=bool(effect), gain=bool(gain),
                  first_win=bool(wait and gain == wait), none=not (wait or effect))
    row = (*map(encode, actual.actions), wait, split, effect, gain,
           int(joint), int(not lost), int(harmed), int(transfer), net)
    return counts, row


def arms(plant, times, additions=()):
    size = len(times[0])
    for bit, label in enumerate(("now", "fixed")):
        yield label, field.run(plant, times, fixed=field.constant_plan(size, bit))
    for key, make in (("erase", worker.erased), ("blind", worker.blind),
                      ("wrongA", worker.wrong), ("A", worker.Worker), *additions):
        instance = field.run(plant, times, make=make)
        yield key, instance
        if key in ("A", "B"):
            yield "shift"+key, field.run(plant, times, fixed=field.shift(instance))


def worlds(sizes):
    for size in sizes:
        options = field.calendars(size)
        for plant, u, v in product(field.PLANTS, options, options):
            yield (size, plant, u, v), (field.arrivals(u), field.arrivals(v))


def summarize(data):
    return csv_text("size plant arm " + " ".join(FIELDS),
                    ((*key, *(v[k] for k in FIELDS)) for key, v in sorted(data.items())))


def logs(sizes, additions=(), visit=None):
    totals = defaultdict(Counter)
    records = []
    for key, times in worlds(sizes):
        series = dict(arms(key[1], times, additions))
        for name, result in series.items():
            metrics, line = evaluate(series["now"], result)
            records.append((*key, name, *line))
            totals[key[:2]+(name,)].update(metrics)
        if visit:
            visit(key, times, series)
    return csv_text(LOG_KEYS, records), summarize(totals)


def forks():
    """Final decision only, neither observer receives a fifth return early."""
    examples = {}
    counts = Counter()
    for owner, u, v in product((0, 1), field.calendars(4), field.calendars(4)):
        locals_seen, outcomes = [], []
        for other in "01":
            times = [field.arrivals(u+"0")[:5], field.arrivals(v+other)[:5]]
            if owner:
                times.reverse()
            actual = []
            for act in (0, 1):
                fixed = [tuple([0]*5), tuple([0]*5)]
                fixed[owner] = (0, 0, 0, 0, act)
                item = field.run("power", times, fixed=fixed)
                history = {"arrivals": times[owner], "actions": item.actions[owner][:4],
                           "returns": [t+x for t, x in zip(times[owner], item.elapsed[owner][:4])]}
                locals_seen.append(history)
                actual.append([sum(x) for x in item.elapsed])
            outcomes.append(actual)
        counts["pairs"] += 1
        counts["identical"] += all(row == locals_seen[0] for row in locals_seen)
        direction = [[y-x for x, y in zip(a, b)] for a, b in outcomes]
        counts["opposite"] += max(direction[0]) < 0 < min(direction[1])
        examples.setdefault(str(owner), dict(own=u, peer=v, local=locals_seen[0],
                                              totals=outcomes, delay_minus_now=direction))
    return dict(counts=counts, examples=examples)


def develop():
    cases, table = logs((3,))
    return {"dev.csv": cases, "dev_totals.csv": table, "forks.json": nice(forks())}


if __name__ == "__main__":
    print(develop()["dev_totals.csv"], end="")
