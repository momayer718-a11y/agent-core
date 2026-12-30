"""Replay possible baseline statistics by stepping over the original waves."""

from collections import Counter

import reference as ref


def add(stats, value):
    total, worst, late = stats
    return total+value, max(worst, value), late+int(value > 2)


def reachable(case, label, record):
    trial = record["arms"][label]
    seen = ref.metrics(ref.decode(trial))
    frontier = {((0, 0, 0), (0, 0, 0))}
    pending = []
    exposed = [0, 0]
    for k, (a, b) in enumerate(zip(*ref.calendar(case))):
        if a != b:
            costs = [(1, 1)]
        elif int(trial[0][k])//3 == int(trial[1][k])//3:
            costs = [(3, 1)] if int(trial[0][k])%3 else [(1, 3)]
        else:
            pending.append(k)
            costs = [(1, 3), (3, 1)]
            exposed[1-int(case[3][k])] += 1
        frontier = {(add(left, x), add(right, y)) for left, right in frontier for x, y in costs}
    allowed = {s: ref.wins(s, seen) for s in frontier}
    actual = tuple(ref.metrics(ref.decode(record["arms"]["now"])))
    yes = allowed[actual]
    facts = None
    if yes:
        # Enumerate all pairs of numbers of true losses revealed. Testing all still
        # reachable score pairs suffices because each hidden loss adds exactly two.
        guarantees = []
        for a in range(exposed[0]+1):
            for b in range(exposed[1]+1):
                remaining = [ok for s, ok in allowed.items()
                             if s[0][2] >= actual[0][2]-exposed[0]+a
                             and s[1][2] >= actual[1][2]-exposed[1]+b]
                if remaining and all(remaining):
                    guarantees.append([a, b])
        facts = min(guarantees, key=sum)
        ref.TEST.assertEqual([x for x in guarantees if sum(x) == sum(facts)], [facts])
    return dict(hidden=pending, possible=any(allowed.values()), certain=all(allowed.values()),
                joint=yes, facts=facts)


def verify(data, report):
    ref.same(sorted(report), ["contrast", "recent"])
    for label in report:
        rows = [reachable(r["case"], label, r) for r in data]
        ids = {}
        for i, trace in enumerate(data):
            # Demand and both timing words determine all the visible work here.
            key = tuple(trace["case"][1:3]+trace["arms"][label][:2])
            ids.setdefault(key, []).append(i)
        mixed = [batch for batch in ids.values()
                 if 0 < sum(rows[k]["joint"] for k in batch) < len(batch)]
        marked = {i for batch in mixed for i in batch}
        true = [i for i, row in enumerate(rows) if row["joint"]]
        summary = dict(groups=len(ids), mixed=len(mixed), mixed_cases=len(marked),
                       mixed_joint=len(marked.intersection(true)), observed=len(true),
                       possible=len(data)-sum(not row["possible"] for row in rows),
                       certain=len(data)-sum(not row["certain"] for row in rows),
                       proof_sizes=Counter(str(sum(rows[i]["facts"])) for i in true))
        ref.same(report[label], dict(cases=rows, conflicts=mixed, totals=summary))
