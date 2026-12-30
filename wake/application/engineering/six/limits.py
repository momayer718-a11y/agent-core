"""Post hoc comparisons on already drained blocks. No worker is started here."""

from collections import Counter, defaultdict
from unittest import TestCase

from grade import contrast

T = TestCase()


def visible(rows, k):
    now = rows[k][0]
    return tuple((now-a, w, s-a if s <= now else None,
                  d-a if h <= now else None, h-a if h <= now else None)
                 for a, w, s, d, h in rows[:k])


def use_window(key):
    # Reconstruct what the existing rule does, including on keep histories.
    age = [x[0] for x in key]+[0]
    gaps = [a-b for a, b in zip(age, age[1:])]
    q = next(m+1 for m, g in enumerate(gaps[:-1]) if g < gaps[0])
    T.assertGreaterEqual(key[0][3]-key[0][2], 3)
    return key[q][2] == key[q][1] and age[0] < len(gaps)*gaps[0]


def compress(table):
    groups = []
    count = Counter({name: 0 for name in (
        "groups decisions safe mixed_groups mixed_decisions robust_groups robust_decisions "
        "acted hit missed extra harmful_action").split()})
    for key, items in table.items():
        action = use_window(key)
        good = [pair for pair, outcome in items if outcome]
        bad = [pair for pair, outcome in items if not outcome]
        n = len(items)
        groups.append([*items[0][0], n, len(good), int(action),
                       good[0] if good else None, bad[0] if bad else None])
        count.update(groups=1, decisions=n, safe=len(good), acted=n*action,
                     mixed_groups=int(0 < len(good) < n), mixed_decisions=n if good and bad else 0,
                     robust_groups=int(not bad), robust_decisions=0 if bad else n,
                     hit=n if not bad and action else 0, missed=n if not bad and not action else 0,
                     extra=n if bad and action else 0, harmful_action=len(bad)*action)
    return {"counts": count, "rows": sorted(groups)}


def compute(data, indices):
    compared = {"all": Counter(), "both": Counter()}
    grouped = {"keep": defaultdict(list), "window": defaultdict(list)}
    T.assertEqual(len(indices), 1152)
    for i, pointer in enumerate(indices):
        block = data[pointer]
        work = block["work"]
        window = block["extra"]["window"]
        keep, stop = (work["arms"][tag] for tag in ("keep", "stop"))
        cost = contrast(work["calm"], window)
        compared["all"].update(cost)
        if contrast(keep, window)["both"]:
            compared["both"].update(cost)
        q = work["case"][-1].index("1")
        for k in range(q+1, 12):
            a, b = keep[0][k], keep[1][k]
            T.assertEqual([a[1], stop[0][k][1]], [1, 0])
            for trace in (keep, stop, window):
                x, y = trace[0][k], trace[1][k]
                T.assertEqual(x[0], a[0])
                T.assertEqual(x[2]-x[0]-x[1], a[2]-a[0]-a[1])
                T.assertEqual(y[:3], b[:3])
                T.assertLess(max(peer[k-1][3] for peer in trace[:2]), min(x[0], y[0]))
            good = stop[0][k][3] < a[3] and stop[1][k][3] <= b[3]
            did = window[0][k][1] == 0
            for side in [0, 1]:
                T.assertEqual(window[side][k], (stop if did else keep)[side][k])
            for tag, trail in (("keep", keep), ("window", window)):
                key = visible(trail[0], k)
                T.assertEqual(use_window(key), did)
                grouped[tag][key].append(([i, k], good))
    return {"calm": compared, **{name: compress(table) for name, table in grouped.items()}}
