"""Post hoc structural check. No new pulses or interventions."""
from collections import Counter
from pathlib import Path
from random import Random
import json
from world import draw


def ancestors(seed):
    rng = Random(seed)
    draw(rng)
    rules, _ = draw(rng)
    cone = {0, 1}
    todo = list(cone)
    while todo:
        inputs, table = rules[todo.pop()]
        for bit, source in enumerate(inputs):
            if source in cone:
                continue
            if any(((table >> v) ^ (table >> (v ^ (1 << bit)))) & 1
                   for v in range(8)):
                cone.add(source)
                todo.append(source)
    return sorted(cone)


if __name__ == '__main__':
    counts = Counter()
    examples = {}
    for row in Path(__file__).with_name('data.jsonl').read_text().splitlines():
        d = json.loads(row)
        if not d['probes']:
            continue
        x, y, _ = d['states']
        cone = ancestors(d['seed'])
        inside = [i for i in cone if (x ^ y) >> i & 1]
        reveals = any(t >= 0 for t, _ in d['probes'])
        assert inside or not reveals
        key = ('reachable' if inside else 'outside', reveals)
        counts[key] += 1
        examples.setdefault(key, (d['seed'], cone, inside))
    print(counts, examples)

    from world import engine, orbit
    rng = Random(34282)
    draw(rng)
    step = engine(draw(rng)[0])
    for x in (544, 800):
        assert step(x) == x
        path, start = orbit(step, x ^ 128)
        assert path[start:] == [544]
        print(x, path, 'lights', [s % 4 for s in path])
