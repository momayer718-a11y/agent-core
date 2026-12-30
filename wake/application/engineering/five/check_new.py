"""Independent replay of the second batch. No imports from the measurement code."""

from collections import Counter
from functools import partial
from itertools import product

import reference as ref


def decide(prior, now, mismatch, *, length, use_cost):
    points = [v[0] for v in prior] + [now]
    gaps = [j-i for i, j in zip(points, points[1:])]
    keys = {i: gaps[i-length:i] for i in range(length, len(points))}
    ready = [i for i in keys if i < len(prior) and (keys[i] != keys[len(prior)]) == mismatch]
    if not ready:
        return 0, None
    elapsed = [e-a for a, w, e in prior]
    if not use_cost:
        k = max(ready)
        return int(prior[k][1] == 0 and elapsed[k] >= 2), k
    direct = {i for i, (_, wait, _) in enumerate(prior) if wait == 0}
    possible = direct.intersection(ready)
    if not possible:
        return 0, None
    src = max(possible)
    gain = elapsed[src]-min(elapsed[j] for j in direct)
    last = max(ready)
    if last != src and elapsed[last] >= elapsed[src]:
        gain = 0
    return int(gain >= 2), src


MAIN = {"recent": ref.simple, "contrast": partial(decide, length=2, use_cost=True)}
ALL = {**MAIN, "double": partial(decide, length=2, use_cost=False),
       "reserve": partial(decide, length=1, use_cost=True)}


def held_grid():
    orders = [p*(16//len(p)) for p in ("01", "10", "0011", "1100")]
    return [[device, a*4, b*4, o] for device in ["later", "inline", "queue"]
            for jump in [1, 2] for a, b in product(shapes(jump), repeat=2) for o in orders]


def shapes(d):
    return [format(i, "04b").replace("1", str(d)) for i in range(16) if i.bit_count() == 2]


def verify_fork(records):
    expected = []
    for kind in ("later", "inline", "queue"):
        for actor in [0, 1]:
            for peer in ("0110", "0111"):
                case = [kind, "1100", peer, "0101"]
                if actor == 1:
                    case = [kind, peer, "1100", "1010"]
                forced = [[0]*4 for _ in range(2)]
                forced[actor][3] = 1
                direct = ref.model(case, None, "now")[0]
                delayed = ref.model(case, None, "explicit", explicit=forced)[0]
                times = ref.decode(direct)[actor]
                past = [(a, 0, a+t) for a, t in zip((1, 9, 16), times)]
                natural = {name: fn(past, 24, False) for name, fn in ALL.items()}
                expected.append(dict(case=case, local=actor, past=past,
                                     trials=[direct, delayed], choices=natural))
                ref.same(ref.decode(direct)[1-actor], ref.decode(delayed)[1-actor])
            first, second = expected[-2:]
            ref.same(first["past"], second["past"])
            ref.same(first["choices"], second["choices"])
    ref.same(records, expected)


def check(data, aggregate, split, forks):
    grid = held_grid()
    ref.TEST.assertEqual(len(grid), 864)
    ref.verify(grid, ALL, data, aggregate)
    tables = {}
    for case, entry in zip(grid, data):
        env, offsets, _, tape = case
        bucket = "d{}_p{}".format(2 if "2" in offsets else 1, 1 if tape == tape[:2]*8 else 2)
        score = tables.setdefault(env, {}).setdefault(bucket, {})
        for label in ALL:
            diff, _ = ref.difference(case, entry["arms"]["now"], entry["arms"][label])
            score.setdefault(label, Counter()).update(diff)
    for device in tables.values():
        ref.TEST.assertEqual(len(device), 4)
        for row in device.values():
            for item in row.values():
                ref.TEST.assertEqual(item["count"], 72)
    ref.same(tables, split)
    verify_fork(forks)
