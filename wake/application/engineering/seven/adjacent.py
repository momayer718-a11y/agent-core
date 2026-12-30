"""Post hoc alignment of completed traces and precomputed single-deletion checks."""

from collections import Counter
from unittest import TestCase

T = TestCase()


def pair(data, measurements):
    T.assertEqual(len(data), len(measurements["rows"]))
    positions, borrowed = [], []
    changes, probes = Counter(), Counter()
    for i, item in enumerate(data):
        bills, logs = measurements["rows"][i]
        arms = item["arms"]
        old, new, base = (arms[key][0] for key in ("exact", "neutral", "keep"))

        def classify(name):
            sequence = arms[name][0]
            single = bills[name][2]
            repeat = len(set(sequence[k][0] for k in single)) < len(single)
            better = any(a[4] < b[4] for a, b in zip(sequence, base))
            loss = any(a[j] > b[j] for a, b in zip(sequence, base) for j in (4, 5, 6))
            sensitive = any(row[1] for row in logs[name][1])
            return int(repeat), int(repeat and sensitive and better and not loss)

        def moves(rows):
            return {k for k in range(4, 16) if not rows[k][1]}

        before, after = moves(old), moves(new)
        additions, cancelled = after-before, before-after
        first, second = set(bills["exact"][2]), set(bills["neutral"][2])
        lost, gained = first-second, second-first
        connected = {k for k in lost if k in after and ({k-1, k+1} & additions)}
        a, b = classify("exact"), classify("neutral")
        changed = any(x[4] > y[4] for x, y in zip(new, old))
        changes.update(count=1, added=len(additions), cancelled=len(cancelled),
                       added_known=len(additions-set(bills["neutral"][3])),
                       kept=len(first & second), lost=len(lost), gained=len(gained),
                       connected=len(connected), worse_a=int(changed))
        for col, title in enumerate(("repeat", "criterion")):
            changes[title+"_"+str(a[col])+str(b[col])] += 1
        positions.append([sorted(additions), sorted(cancelled), sorted(lost), sorted(gained),
                          sorted(connected), list(a), list(b)])
        log = {k: js for k, js, reverse in logs["neutral"][1]}
        for k in bills["neutral"][3]:
            controls = log.get(k, [])
            short = [j for j in controls if new[j][2] == new[j][1]]
            long = [j for j in controls if new[j][2] > new[j][1]]
            for j in short:
                T.assertEqual(new[j][1], 1)
                remaining = new[:j]+new[j+1:k]
                T.assertIn((0, 3), [tuple(x[2:4]) for x in remaining])
                T.assertIn((1, 1), [tuple(x[2:4]) for x in remaining])
                T.assertEqual([x for x in remaining if x[2] > x[1]],
                              [x for x in new[:k] if x[2] > x[1]])
            probes.update(count=1, short=int(bool(short)), long=int(bool(long)),
                          both=int(bool(short and long)), neither=int(not controls),
                          short_rows=len(short), long_rows=len(long))
            borrowed.append([i, k, short, long])
    return dict(changes=changes, probes=probes, positions=positions, borrowed=borrowed)
