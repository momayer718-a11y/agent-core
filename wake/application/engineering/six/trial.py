"""Holdout runs and paired forced schedules. The scripts are observer controls only."""

from collections import Counter, defaultdict
from functools import partial
from itertools import product

import bench
from grade import contrast, report, state
from rules import habit
from runs import CHANNELS, WORLDS, measure, one
from variants import VERSIONS


def held():
    for world, d, gate, priority, p, k in product(
            WORLDS, CHANNELS, (0, 1), "BA", (10, 14), (-1, 7, 9, 11)):
        yield [world, d, gate, priority, p, 3, one(k)]


def frame(rows, here):
    at = rows[here][0]
    prior = []
    for a, wait, sent, done, known in rows[:here]:
        prior.append((at-a, wait, sent-a if sent <= at else None,
                      done-a if known <= at else None, known-a if known <= at else None))
    return tuple(prior)


def summarize(keys, statuses):
    groups = defaultdict(list)
    for i, key in keys.items():
        groups[key].append(i)
    mixed = []
    least = count = 0
    for values in groups.values():
        items = Counter(statuses[i] for i in values)
        if items["helps"] and items["harms"]:
            mixed.append(values)
            count += len(values)
            least += min(items["helps"], items["harms"])
    return dict(count=len(keys), groups=len(groups), mixed_cases=count,
                mixed=len(mixed), minority=least, conflicts=mixed)


def visibility(data):
    result = {}
    for priority in ["all", "A", "B"]:
        status, earlier, whole, stopped = {}, {}, {}, {}
        for i, record in enumerate(data):
            case, arms = record["case"], record["arms"]
            if priority != "all" and case[3] != priority:
                continue
            trigger = case[-1].find("1")
            if trigger not in range(11):
                continue
            status[i] = state(arms["keep"], arms["stop"])
            earlier[i] = frame(arms["keep"][0], trigger+1)
            whole[i] = tuple(tuple(row) for row in arms["keep"][0])
            stopped[i] = tuple(tuple(row) for row in arms["stop"][0])
        result[priority] = {name: summarize(source, status) for name, source in (
            ("before", earlier), ("kept", whole), ("stopped", stopped))}
    return result


def forced(memory, actions):
    if len(memory) < 6:
        return habit(memory)
    return int(actions[len(memory)-6])


def paired(data):
    lookup = {tuple(row["case"]): i for i, row in enumerate(data)}
    for i, row in enumerate(data):
        if row["case"][0] == "move":
            yield i, lookup[("buffer", *row["case"][1:])]


def scripts(data, progress=None):
    logs = []
    with bench.workplace() as place:
        for left, right in paired(data):
            both = [data[left], data[right]]
            case = both[0]["case"]
            anchor = case[-1].find("1")
            seals, equal, useful, later = [], [], [], []
            for n in range(64):
                word = format(n, "06b")
                trajectories = []
                gains = []
                for item in both:
                    trail = bench.play(place, item["case"], partial(forced, actions=word))
                    bench.T.assertEqual("".join(str(a[1]) for a in trail[0][6:]), word)
                    if n == 63:
                        bench.T.assertEqual(trail, item["arms"]["keep"])
                    trajectories.append(trail)
                    gains.append(contrast(item["arms"]["keep"], trail)["gain"])
                seals.append([bench.seal(trace) for trace in trajectories])
                if trajectories[0][0] == trajectories[1][0]:
                    equal.append(n)
                if all(gains):
                    useful.append(n)
                    if 6 <= anchor < 11 and "0" not in word[:anchor-5]:
                        later.append(n)
            logs.append(dict(pair=[left, right], seals=seals, equal=equal, useful=useful, later=later))
            if progress:
                progress(len(logs))
    return logs


def run(progress=None):
    data = measure(held(), VERSIONS, progress)
    return data, report(data, VERSIONS), visibility(data)
