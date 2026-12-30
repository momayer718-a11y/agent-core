"""Independent enumeration for the relay series, using stock counts, not queues."""

import itertools
from unittest import TestCase

from crosscheck import audit, pack, same

TEST = TestCase()
SHIFTS = ["0011110011111111", "1001111001111111", "1100111100111111"]
SUPPLY = ["2222222222222222", "1111111111111111", "2202020202222222"]


def _grid():
    schedules = SHIFTS + ["0010110011111111", "0010100011111111",
                          "0000010011111111", "1110011111111111"]
    for kind in ["queue", "slots"]:
        for p in [0, 1]:
            for depth in [0, 1, 2]:
                for local in schedules:
                    for supply in SUPPLY:
                        for stop in [False, True]:
                            for origin in ["direct", "outside"]:
                                yield dict(first=p, depth=depth, kind=kind, capacity=3,
                                           local=local, demand=SHIFTS[0], gate=origin, stop=stop,
                                           offers=supply[:10]+"0"*6 if stop else supply,
                                           base_offers=supply)


def _model(case, suppressed):
    columns = [[] for _ in range(9)]
    p = case["first"]
    for source in range(3):
        level = 3 * int(source not in suppressed)
        transit = 0
        for t in range(16):
            demand = int(SHIFTS[0][t])
            amount = int(case["offers"][t]) * int(source not in suppressed)
            if source == 1-p:
                delivery = raw = min(level, int(case["local"][t]))
            else:
                delivery = min(demand, transit+level)
                if demand:
                    raw = max(0, delivery-transit)
                else:
                    raw = min(level, 1, case["depth"]-transit)
                transit += raw-delivery
                TEST.assertTrue(0 <= transit <= case["depth"])
            arriving = min(amount, 3-level+raw)
            level += arriving-raw
            TEST.assertTrue(0 <= level <= 3)
            for i, value in enumerate((raw, delivery, arriving)):
                columns[source+3*i].append(str(value))
    strings = ["".join(field) for field in columns]
    chosen = p if case["gate"] == "direct" else 2
    return strings + [strings[chosen+3]]


def _pairs(data, timeline):
    lookup = {pack(row["case"]): i for i, row in enumerate(data)}
    pairs = []
    for kind, (u, v), offer, dry in itertools.product(
            ["queue", "slots"], itertools.combinations(range(3), 2), SUPPLY, [False, True]):
        form = {"kind": kind, "demand": SHIFTS[0], "offers": offer[:10]+"000000" if dry else offer,
                "base_offers": offer, "stop": dry, "gate": "direct", "capacity": 3}
        i = lookup[pack(dict(form, first=0, depth=u, local=SHIFTS[v]))]
        j = lookup[pack(dict(form, first=1, depth=v, local=SHIFTS[u]))]
        one, two = data[i], data[j]
        left, right = one["traces"][0], two["traces"][0]
        pairs.append({"kind": kind, "depths": [u, v], "indices": [i, j],
                      "same_observation": all(left[k] == right[k] for k in (6, 7, 9)),
                      "same_raw_pulls": left[:2] == right[:2],
                      "same_judgments": one["paths"] == two["paths"] and one["seal"] == two["seal"],
                      "different_refills": left[6] != left[7] and right[6] != right[7],
                      "effect": [timeline[k]["effect"] for k in (i, j)],
                      "T": [timeline[k]["T"] for k in (i, j)]})
    TEST.assertEqual(len(pairs), 36)
    return pairs


def check(policy, data, timeline, totals, depths):
    expected = dict(old=1, capacity=3, names=["J", "K"], max_offer=2,
                    calibration=dict(queue=[1]*4, slots=[1]*4),
                    rules=dict(single=["point", 0], all_spans=["span", 0],
                               allow_one=["span", 1], allow_two=["span", 2]))
    same(policy, expected)
    cases = list(_grid())
    TEST.assertEqual(len(cases), 1008)
    TEST.assertEqual(sorted(depths), ["0", "1", "2"])
    audit(policy, cases, data, timeline, totals, _model)
    for depth in range(3):
        selection = [i for i, x in enumerate(cases) if x["depth"] == depth]
        audit(policy, [cases[i] for i in selection], [data[i] for i in selection],
              [timeline[i] for i in selection], depths[str(depth)], _model)
    pairs = _pairs(data, timeline)
    return pairs
