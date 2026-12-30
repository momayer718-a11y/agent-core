"""Generate ordinary two-batch histories. Give fit() counts only."""

from collections import Counter
from itertools import permutations, product
import csv
import io
import json
import sys

from inference import ALL, LANES, fit, read_marks


def digits(values):
    return "".join(map(str, values))


def table(header, rows):
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(header.split())
    writer.writerows(rows)
    return output.getvalue()


def batch(route, capacity, miss, label):
    marks = sorted(route[i] for i in LANES for _ in range(capacity[i] - (i == miss)))
    # IDs and reader order carry no sender information.
    rows = [(f"{label}.{k}", mark, reader) for reader in ("east", "west")
            for k, mark in enumerate(marks)]
    return capacity, tuple(map(len, read_marks(rows)))


def worlds():
    layouts = sorted(set(permutations((1, 1, 2, 2))))
    for route in ALL:
        batches = [[batch(route, c, miss, label) for c in layouts for miss in LANES]
                   for label in ("past", "recent")]
        for history in product(*batches):
            yield history, route


def train():
    observed = Counter(history for history, _ in worlds())
    models = {ALL, *((p,) for p in ALL)}
    sizes = Counter()
    records = []
    for obs, weight in sorted(observed.items()):
        last = fit(obs[-1:])
        both = fit(obs)
        models.update((last, both))
        records.append((obs, last, both, weight))
        for method, n in (("none", 24), ("last", len(last)), ("both", len(both)), ("known", 1)):
            sizes[method, n] += weight
    index = {model: i for i, model in enumerate(sorted(models))}
    rules = [[digits(p) for p in model] for model in index]
    ids = ((*[digits(x) for pair in obs for x in pair], index[last], index[both], weight)
           for obs, last, both, weight in records)
    return {
        "rules.json": json.dumps(rules, separators=(",", ":")) + "\n",
        "histories.csv": table("c1 d1 c2 d2 last both worlds", ids),
        "fit.csv": table("method candidates worlds",
                         ((*k, n) for k, n in sorted(sizes.items()))),
    }


if __name__ == "__main__":
    sys.stdout.write(train()[sys.argv[1]])
