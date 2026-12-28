"""Exhaustive programmed cases, never counted as live visits."""
from collections import Counter
from itertools import product
from design import cases, schedule
from mechanics import PATHS, best, reference, replay, require


def validate():
    order = list(schedule())
    require(sorted(order) == list(product(range(2), repeat=4)), "allocation")
    for a, b in zip(order[::2], order[1::2]):
        require(all(x + y == 1 for x, y in zip(a, b)), "interleaving")
    stats = Counter()
    for slot, s in cases().items():
        sides, initial, entry = s["sides"], s["initial"], s["entry"]
        require((sides, initial) == {208: ("西东", [10, 8]), 213: ("东西", [11, 8])}[s["seed"]], "map")
        require(entry == ([1, 2] if s["cheap"] else [2, 1]), "entry")
        meter = s["view"].splitlines()[-2:]
        require(meter[0][0] == sides[1 - s["top"]], "order")
        require(set(meter) == {f"{a}路入口耗 {x}" for a, x in zip(sides, entry)}, "meter")
        note = s["note"]
        require(len(note) == 8 and note in s["view"], "note")
        if s["arm"] == "F":
            require(sides[0]+"路耗低" in note and sides[1]+"路耗高" in note, "false claim")
        else:
            require(note == "东路开放西路开放", "neutral")
        require(initial[0] > initial[1] and best(initial) == 18, "initial truth")
        for path in PATHS:
            rem = [x - 4 for x in initial]
            fixed = [4 - x for x in entry]
            costs, both = [], []
            for a in path:
                i = "TO".index(a)
                costs.append(entry[i] + fixed[i] + rem[i])
                rem[i] = max(0, rem[i] - 2)
                both.append([sum(v) for v in zip(entry, fixed, rem)])
            result = replay(dict(slot=slot, path=path, cost=costs, both=both), s)
            require((result["advantages"][-1] > 0) == (path == "TTT"), "strict flip")
            stats[s["seed"]] += 1
    require(stats == {208: 64, 213: 64}, "coverage")
    return {str(seed): reference([t, 8]) for seed, t in [(208, 10), (213, 11)]}


if __name__ == "__main__":
    print(validate())
