"""Ambiguity of the next decision. These comparisons stay outside the writer."""

from collections import defaultdict
from unittest import TestCase

from peermatch import compare

T = TestCase()


def visible(mask):
    return [(mask >> j) & 1 for j in range(3)]


def table(groups):
    classes = []
    mixed = covered = least = support = unanimous = 0
    for entries in groups.values():
        yes = [pos for pos, ok in entries if ok]
        no = [pos for pos, ok in entries if not ok]
        classes.append([entries[0][0], len(entries), len(yes),
                        yes[0] if yes else None, no[0] if no else None])
        if yes and no:
            mixed += 1
            covered += len(entries)
            least += min(len(yes), len(no))
        support += len(yes)
        if not no:
            unanimous += len(yes)
    return dict(rows=classes, groups=len(classes), mixed=mixed, covered=covered,
                least=least, possible=support, certain=unanimous,
                count=sum(len(x) for x in groups.values()))


def proof(data):
    banks = {name: defaultdict(list) for name in ("own", "safe", "new_own", "new_safe")}
    memo = []
    for i, rec in enumerate(data):
        arms = rec["arms"]
        one, zero = arms["paid"][0], arms["bare"][0]
        old, peers = [], []
        for k, (x, y) in enumerate(zip(one, zero)):
            T.assertEqual((x[1], y[1]), (1, 0))
            T.assertEqual(x[0], y[0])
            T.assertEqual(x[2]-1, y[2])
            for z in arms.values():
                observed = z[0][k]
                T.assertEqual(observed, (x if observed[1] else y))
            if k >= 4:
                identity = (tuple(old), x[0])
                new = all(v["different"] for v in compare(visible(x[0]), peers))
                own = y[4] < x[4]
                safe = own and y[5] <= x[5] and y[6] <= x[6]
                for key, value in (("own", own), ("safe", safe)):
                    banks[key][identity].append(([i, k], value))
                    if new:
                        banks["new_"+key][identity].append(([i, k], value))
            peers.append(dict(id=str(k), values=visible(x[0])))
            old.append((x[0], x[2]-1))
        memo.append([(tuple(x[:4]), tuple(y[:4])) for x, y in zip(one, zero)])
    # Rows are ordered by calendar, wiring, mechanism and downstream slot.
    pairs, triples = [], []
    T.assertEqual(len(data) % 6, 0)
    for start in range(0, len(data), 6):
        for i in [start, start+3]:
            triples.append([i, i+1, i+2])
            for j in (i+1, i+2):
                T.assertEqual(memo[i], memo[j])
                for name, trace in data[i]["arms"].items():
                    alt = data[j]["arms"][name]
                    T.assertEqual(trace[1], alt[1])
                    T.assertEqual([v[:4] for v in trace[0]], [v[:4] for v in alt[0]])
        for i in range(start, start+3):
            j = i+3
            a, b = data[i]["case"], data[j]["case"]
            T.assertEqual(a[:1]+a[2:], b[:1]+b[2:])
            T.assertEqual([a[1], b[1]], ["bind", "carry"])
            k = next((n for n, row in enumerate(memo[i]) if row != memo[j][n]), None)
            T.assertEqual(k, next((n for n, ch in enumerate(a[-1]) if not int(ch) & a[0]), None))
            if k is not None:
                T.assertEqual(memo[i][k][0][0], memo[j][k][0][0])
                T.assertNotEqual(memo[i][k][1], memo[j][k][1])
                T.assertNotEqual(memo[i][k][0], memo[j][k][0])
            pairs.append([i, j, k])
    return dict(groups={key: table(d) for key, d in banks.items()}, pairs=pairs, triples=triples)
