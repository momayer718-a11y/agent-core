"""Generate or verify the two fixed cohorts with Python 3.14."""
import json
from pathlib import Path
from random import Random
import sys

HERE = Path(__file__).parent
SETS = {"pilot": range(1, 65), "test": range(1001, 1257)}
COLORS = "012"


def produce(rng):
    last = dict.fromkeys(COLORS, -1)
    stream = ""
    for t in range(24):
        off = rng.choice(COLORS) if rng.random() < .25 else None
        available = [c for c in COLORS if c != off]
        oldest = min(last[c] for c in available)
        c = rng.choice([c for c in available if last[c] == oldest])
        last[c] = t
        stream += c
    return stream


def chain(material, seed, learn):
    weights = [[1]*3 for _ in COLORS]
    for a, b in zip(material, material[1:]):
        weights[int(a)][int(b)] += 1
    rng = Random(seed)
    path = rng.choice(COLORS)
    for _ in range(96):
        row = weights[int(path[-1])]
        c = rng.choices(COLORS, weights=row)[0]
        path += c
        if learn:
            row[int(c)] += 1
    return path


def trial(s):
    src = produce(Random(10*s))
    bag = list(src)
    Random(10*s+1).shuffle(bag)
    inputs = {"closed": "", "direct": src, "shuffled": "".join(bag)}
    result = dict(seed=s, inputs=inputs)
    for mode in ("learn", "fixed"):
        result[mode] = {k: chain(v, 10*s+2, mode == "learn")
                        for k, v in inputs.items()}
    return result


def direction(x):
    net = sum((0, 1, -1)[(int(b)-int(a)) % 3] for a, b in zip(x, x[1:]))
    return (1 if net > 0 else -1) if abs(net)*2 >= len(x)-1 else 0


def events(src, path):
    d = direction(src)
    w = [direction(path[i:i+25]) for i in range(0, 96, 24)]
    stable = w[-1] != 0 and w[-1] == w[-2]
    return dict(n=True, weak=d == 0, match=stable and d == w[-1],
                reverse=stable and d == -w[-1], stable=stable,
                lost=d != 0 and d == w[0] and w[-1] == 0,
                new=d == 0 and stable, quiet=not any(w), mono=len(set(path)) == 1)


def cohort(name, save):
    rows = [trial(s) for s in SETS[name]]
    summary = {}
    for mode in ("learn", "fixed"):
        for arm in rows[0]["inputs"]:
            counts = [events(r["inputs"]["direct"], r[mode][arm]) for r in rows]
            summary[mode+'_'+arm] = {k: sum(c[k] for c in counts) for k in counts[0]}
    raw = ''.join(json.dumps(r)+'\n' for r in rows)
    for suffix, data in [(".jsonl", raw), (".json", json.dumps(summary, indent=2)+'\n')]:
        file = HERE / (name+suffix)
        if save:
            with file.open('x') as f:
                f.write(data)
        else:
            assert data == file.read_text()
    print(name, *summary.items(), sep='\n')


if __name__ == "__main__":
    if len(sys.argv) == 1:
        for name in SETS:
            cohort(name, False)
    else:
        cohort(sys.argv[1], True)
