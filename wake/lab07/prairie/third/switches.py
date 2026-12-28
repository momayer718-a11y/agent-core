"""Emit one JSON record per world to stdout."""
import json
from random import Random


def world(seed):
    rng = Random(seed)
    rules = [(*rng.sample(range(10), 2), rng.randrange(16)) for _ in range(10)]
    initial = rng.randrange(1024)
    step = [sum(((t >> (2*((x >> a) & 1) + ((x >> b) & 1))) & 1) << i
                for i, (a, b, t) in enumerate(rules)) for x in range(1024)]
    assert all(0 <= x < 1024 for x in step)
    # After 1024 ticks every start is on a cycle. Equal projections
    # mean eventual coincidence at equal times, including phase.
    jump = step
    for _ in range(10):
        jump = [jump[x] for x in jump]
    label = {}
    for x in set(jump):
        if x not in label:
            cycle = [x]
            while step[cycle[-1]] != x:
                cycle.append(step[cycle[-1]])
            label.update(dict.fromkeys(cycle, min(cycle)))
    seen = set()
    start = initial
    while start not in seen:
        seen.add(start)
        start = step[start]
    out = dict(seed=seed, start=start, counts=[], hits=[])
    ref = start
    waves = [start ^ (1 << i) for i in range(10)]
    for delay in range(1, 17):
        ref = step[ref]
        waves = [step[x] for x in waves]
        if delay not in (1, 2, 4, 8, 16):
            continue
        eligible = live = 0
        for i, x in enumerate(waves):
            if jump[start ^ (1 << i)] != jump[start]:
                continue
            for j, (a, b, _) in enumerate(rules):
                bit = 1 << j
                if j == i or jump[ref ^ bit] != jump[ref]:
                    continue
                eligible += 1
                live += x != ref
                target = label[jump[x ^ bit]]
                if target != label[jump[ref]]:
                    assert x != ref
                    hidden = not ((x ^ ref) & (bit | (1 << a) | (1 << b)))
                    out['hits'].append([delay, i, j, ref, x, target, int(hidden)])
        out['counts'].append([eligible, live])
    return out


if __name__ == '__main__':
    for seed in range(31000, 32000):
        print(json.dumps(world(seed), separators=(',', ':')))
