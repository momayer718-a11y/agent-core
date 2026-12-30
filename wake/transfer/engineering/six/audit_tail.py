"""Independent reconstruction of the five interventions, tails and lower bound."""

from collections import defaultdict
import csv
from io import StringIO
import json
from math import lcm
from pathlib import Path

from clockcheck import clock, ledgers, offsets, replay, require, words


def mask(flags):
    return sum(2**(2-i) for i, f in enumerate(flags) if f)


def start_wait(log):
    return tuple(int(t > 2+w) for t, w in zip(log[1][-1][2:], log[0][-1][2:]))


def follow(days, state):
    """One side only. Observe every complete forcing period, then trim the prefix."""
    seen, path = {}, []
    while state not in seen:
        require(len(seen) < 8, "single-side bound")
        seen[state] = len(path)
        for row in days:
            raw, elapsed, finish = clock(row, (1, 0)+state)
            path.append((state, elapsed[2:]))
            state = tuple(int(elapsed[i+2]-w > 2) for i, w in enumerate(state))
    prefix = seen[state]
    period = len(path)-prefix
    while prefix and path[prefix-1][0] == path[prefix-1+period][0]:
        prefix -= 1
    return prefix, period, path


def at(track, step):
    start, length, path = track
    if step >= start:
        step = start + (step-start) % length
    return path[step]


def joined(a, b):
    prefix, length = max(a[0], b[0]), lcm(a[1], b[1])
    start = mask(x != y for x, y in zip(a[2][0][0], b[2][0][0]))
    if a is b:
        return [start, prefix, length, 0, 0, 0, 0, 0]
    actions = ticks = 0
    delta = [0, 0, 0]
    chosen = [0, 0, 0]
    for n in range(prefix, prefix+length):
        old, new = at(a, n), at(b, n)
        for i, bit in enumerate((4, 2, 1)):
            chosen[i] += new[0][i] - old[0][i]
            if old[0][i] != new[0][i]:
                actions |= bit
            if old[1][i] != new[1][i]:
                ticks |= bit
            delta[i] += new[1][i]-old[1][i]
    require(delta == [2*w for w in chosen], "cycle balance")
    return [start, prefix, length, actions, ticks, *delta]


def check_future(key, extra, logs):
    columns = "start transient period actions times C D E".split()
    for name, ordinary in (("flat", True), ("return", False)):
        size = len(key[0]) if ordinary else lcm(20, len(key[0]))
        days = [offsets(key, n, ordinary) for n in range(18, 18+size)]
        computed = {}
        for label in ("K", "L", "P"):
            w = start_wait(logs[label])
            if w not in computed:
                computed[w] = follow(days, w)
            if label == "K":
                baseline = computed[w]
                continue
            actual = joined(baseline, computed[w])
            prefix = name+"_"+label+"_"
            require(actual == [int(extra[prefix+f]) for f in columns], (key, prefix, actual))


def check_cutoffs(key, extra, orders, keep, local):
    baseline = [row[0] for row in keep[0]]
    cancel = [row[0] for row in local[0]]
    pulse = baseline.copy()
    for i in range(len(cancel)):
        if cancel[i] != baseline[i]:
            pulse[i] = cancel[i]
            break
    records = {"K": keep, "L": local}
    for label in "FPJUV":
        if label == "F":
            log = replay(orders, cancel, fixed=keep)
        elif label == "P":
            log = replay(orders, pulse)
        else:
            log = replay(orders, cancel, fixed=keep, cut=" JUV".index(label))
        records[label] = log
        require(log[-1] == extra[label], (key, label))
        if label in "FP":
            net = sum(map(sum, log[1][6:]))-sum(map(sum, keep[1][6:]))
            require(net == int(extra["net_"+label]), (key, "net"))
    check_future(key, extra, records)


def identifiers(key, orders, keep, local):
    # Sufficient equivalent coordinates. The receiver knows the age of each job,
    # its own duration and its intentional wait. No preparation or receipt lag.
    h = key[-1]
    ask = orders[h+1][0] + (h+1)*16
    a = tuple((ask-n*16-orders[n][0], keep[1][n][0], keep[0][n][0])
              for n in range(h+1))
    ab = tuple((orders[n][:2], keep[0][n][:2], keep[1][n][:2],
                local[0][n][:2], local[1][n][:2]) for n in range(18))
    return (a, ab)


def lower_bound(answers, ties):
    # Rebuild the classes and check both constant answers for each.
    ordered = defaultdict(list)
    for index, (signal, label, name) in enumerate(answers):
        ordered[signal].append((index, label, name))
    first = None
    repeated = conflicts = errors = 0
    for charges in ordered.values():
        repeated += len(charges) >= 2
        least = min(sum(guess != x[1] for x in charges) for guess in (0, 1))
        errors += least
        if least:
            conflicts += 1
            event = next(x for x in charges if x[1] != charges[0][1])
            if first is None or event[0] < first[0]:
                first = [event[0], charges[0][2], event[2]]
    return dict(groups=len(ordered), repeated=repeated, conflicts=conflicts, minimum=errors,
                first=first[1:] if first else None, decisions=len(answers), ties=ties)


def independent(files, length):
    data = (row for b in words(length)[0] for row in
            csv.DictReader(StringIO(files["extra_"+b+".csv"].decode("ascii"))))
    labels = csv.DictReader(StringIO(files["labels.csv"].decode("ascii")))
    personal, complete = [], []
    total = ties = 0
    for (key, orders, keep, local, valid, values), row in zip(ledgers(files, length), data,
                                                              strict=True):
        total += 1
        require([row[n] for n in "bcdeh"] == list(map(str, key)), (key, "order"))
        check_cutoffs(key, row, orders, keep, local)
        if valid:
            cost = sum(x[0] for x in values)
            name = "_".join(map(str, key))
            require(next(labels) == dict(key=name, net=str(cost),
                                         preferred_wait=str(int(cost > 0)) if cost else ""), key)
            if cost == 0:
                ties += 1
            else:
                a, ab = identifiers(key, orders, keep, local)
                personal.append((a, int(cost > 0), name))
                complete.append((ab, int(cost > 0), name))
    require(next(labels, None) is None, "labels")
    expected = dict(decision=lower_bound(personal, ties), complete=lower_bound(complete, ties))
    require(expected == json.loads(files["views.json"]), "view audit")
    require(total == {2: 5120, 3: 34560}[length], "denominator")
    return total


if __name__ == "__main__":
    dev = {p.name[4:]: p.read_bytes() for p in Path(".").glob("dev_*")}
    print("Independent matched cases", independent(dev, 2))
