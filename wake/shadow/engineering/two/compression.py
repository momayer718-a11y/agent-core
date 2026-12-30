"""Post hoc handoff ablation on the same stable trials, plus a cyclic prior."""

from collections import Counter
from functools import cache
import json

from inference import ALL, LANES, book, catalog, decode
from learn import table
from transfer import HERE, MEASURES, components, measures, trials, weights

CYCLIC = tuple(tuple((i + shift) % 4 for i in LANES) for shift in LANES)


def expand(rule, mode):
    if mode == "raw":
        return rule
    if mode == "edges":
        allowed = [{p[i] for p in rule} for i in LANES]
    elif mode == "blocks":
        allowed = [None] * 4
        for block in components(rule):
            marks = {rule[0][int(i)] for i in block}
            for i in block:
                allowed[int(i)] = marks
    else:
        raise ValueError(mode)
    return tuple(p for p in ALL if all(p[i] in allowed[i] for i in LANES))


def compare():
    models = decode(json.loads((HERE / "rules.json").read_text()))
    rows = (HERE / "forecasts.txt").read_text().splitlines()
    lines = dict(zip(models, rows, strict=True))
    offsets = {q: i * 2 for i, q in enumerate(catalog())}
    tasks = {(p, case): tuple(trials(p, case, offsets)) for p in ALL for case in "AB"}
    both = weights(models)["both"]
    all_pairs = Counter({(models[i], p): n for (i, p), n in both.items()})
    families = {
        "all": all_pairs,
        "six_split": {k: n for k, n in all_pairs.items()
                      if len(k[0]) == 6 and len(components(k[0])) == 2},
        "six_joined": {k: n for k, n in all_pairs.items()
                       if len(k[0]) == 6 and len(components(k[0])) == 1},
        "cyclic": {(CYCLIC, p): 1 for p in CYCLIC},
    }

    def line(model):
        if model not in lines:
            lines[model] = next(book([model]))
        return lines[model]

    @cache
    def evaluate(raw, new, actual, case):
        before, after = line(raw), line(new)
        return Counter((before[i], after[i], truth) for i, truth in tasks[actual, case])

    data = []
    for name, weights_here in families.items():
        for case in "AB":
            for mode in ("raw", "edges", "blocks"):
                pair_counts = Counter()
                changed = lost = lost_name = 0
                for (rule, actual), weight in weights_here.items():
                    widened = expand(rule, mode)
                    for (old, new, truth), n in evaluate(rule, widened, actual, case).items():
                        size = weight * n
                        pair_counts[new, truth] += size
                        changed += size * (old != new)
                        lost += size * (old not in "x?" and new in "x?")
                        lost_name += size * (old.isdigit() and new != old)
                data.append((name, case, mode, *measures(pair_counts), changed, lost, lost_name))
    evaluate.cache_clear()
    header = ["family", "case", "handoff", *MEASURES, "changed", "lost_count", "lost_name"]
    return table(" ".join(header), data)


if __name__ == "__main__":
    print(compare(), end="")
