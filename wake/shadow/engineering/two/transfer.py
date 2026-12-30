"""Reveal the hidden generators only after the frozen answer table is available."""

from collections import Counter
from functools import cache
from itertools import combinations, product
from pathlib import Path
import csv
import json
import sys

from effects import assess
from inference import ALL, LANES, catalog, decode, read_marks, shapes
from learn import digits, table, worlds

METHODS = ("none", "last", "both", "known")
MEASURES = ("judgments right wrong undecided impossible actual_one named_right "
            "named_wrong one_unnamed false_one missed_one").split()
HERE = Path(__file__).resolve().parent


def weights(models):
    index = {m: k for k, m in enumerate(models)}
    saved = {}
    with (HERE / "histories.csv").open() as f:
        for a, b, c, d, last, both, _ in list(csv.reader(f))[1:]:
            saved[a, b, c, d] = (int(last), int(both))
    counts = {method: Counter() for method in METHODS}
    for history, route in worlds():
        obs = tuple(digits(x) for batch in history for x in batch)
        keys = (index[ALL], *saved[obs], index[(route,)])
        for method, model in zip(METHODS, keys, strict=True):
            counts[method][model, route] += 1
    return counts


def rows_at(seen):
    ids = [(f"new.{j}.{n}", j) for j in LANES for n in range(seen[j])]
    return [(e, j, reader) for reader in ("north", "south") for e, j in ids]


def trials(route, case, offsets):
    """Coordinates in the blind table plus truth, in physical slot-mask order."""
    for owners in shapes(case):
        slots = [(owner, route[i]) for i in reversed(LANES)
                 for owner in ("UV" if owners[i] == "*" else owners[i])]
        for bits in product((0, 1), repeat=len(slots)):
            active = [s for s, on in zip(slots, bits) if on]
            raw_counts = tuple(sum(j == k for _, j in active) for k in LANES)
            seen = tuple(map(len, read_marks(rows_at(raw_counts))))
            start = offsets[owners, seen]
            for t, name in enumerate("UV"):
                marks = [j for owner, j in active if owner == name]
                # Truth 'o' is a singleton sharing its mark with a second ID.
                if len(marks) == 1:
                    truth = str(marks[0]) if seen[marks[0]] == 1 else "o"
                else:
                    truth = "m" if marks else "z"
                yield start + t, truth


def category(char):
    return "o" if char.isdigit() else char


def status(predicted, actual):
    if predicted == "?":
        return "undecided"
    if predicted == "x":
        return "impossible"
    return "right" if category(predicted) == category(actual) else "wrong"


def measures(histogram):
    totals = Counter()
    for (guess, truth), n in histogram.items():
        totals["judgments"] += n
        totals[status(guess, truth)] += n
        one, says_one = category(truth) == "o", category(guess) == "o"
        totals["actual_one"] += n * one
        if guess.isdigit():
            totals["named_right" if guess == truth else "named_wrong"] += n
        totals["one_unnamed"] += n * (guess == "o")
        totals["false_one"] += n * (says_one and not one)
        totals["missed_one"] += n * (one and not says_one)
    return [totals[k] for k in MEASURES]


def swaps(route):
    for j, k in combinations(LANES, 2):
        yield tuple(k if v == j else j if v == k else v for v in route)


def evaluate(models, answers, counts, offsets):
    data = {(p, case): tuple(trials(p, case, offsets)) for p in ALL for case in "AB"}
    index = {m: i for i, m in enumerate(models)}

    @cache
    def scan(rule, route, case="A"):
        row = answers[rule]
        pairs = [(row[i], truth) for i, truth in data[route, case]]
        transitions = tuple(status(*pair) for pair in pairs) if case == "A" else ()
        return Counter(pairs), transitions

    results, reversals = [], []
    for method, freq in counts.items():
        histograms = {case: Counter() for case in ("A", "B", "swap")}
        changes = Counter()
        for (rule, route), weight in freq.items():
            for case in "AB":
                for pair, n in scan(rule, route, case)[0].items():
                    histograms[case][pair] += weight * n
            before = scan(rule, route)[1]
            for current in swaps(route):
                now = index[(current,)] if method == "known" else rule
                hist, after = scan(now, current)
                for pair, n in hist.items():
                    histograms["swap"][pair] += weight * n
                for pair, n in Counter(zip(before, after, strict=True)).items():
                    changes[pair] += weight * n
        for case, histogram in histograms.items():
            results.append((case, method, *measures(histogram)))
        reversals.extend((method, *pair, n) for pair, n in sorted(changes.items()))
    scan.cache_clear()
    return (table("case method " + " ".join(MEASURES), results),
            table("method before after judgments", reversals))


def components(model):
    marks = [{p[i] for p in model} for i in LANES]
    groups = [{i} for i in LANES]
    for i, j in combinations(LANES, 2):
        if marks[i] & marks[j]:
            joined = groups[i] | groups[j]
            for k in joined:
                groups[k] = joined
    return sorted({digits(sorted(g)) for g in groups})


def partitions(models, answers, counts, offsets):
    freq = Counter()
    for (k, _), n in counts["both"].items():
        freq[k] += n
    for k, model in enumerate(models):
        blocks = components(model)
        certified = []
        for owners in shapes("A"):
            subset = [i for i in LANES if owners[i] == "U"]
            images = {tuple(sorted(p[i] for i in subset)) for p in model}
            all_cuts = all(answers[k][offsets[owners, d]] not in "?x"
                           for d in product((0, 1), repeat=4))
            if all_cuts != (len(images) == 1):
                raise ValueError("counterexample to fixed-image test")
            if all_cuts:
                certified.append(digits(subset))
        if len(certified) != 2**len(blocks) - 2:
            raise ValueError("counterexample to component count")
        yield k, len(model), freq[k], "|".join(blocks), len(certified), "|".join(sorted(certified))


def examples(answers, offsets):
    history = [["1122", "0122"], ["1212", "0212"]]
    partial = [history[0], history[0]]
    item = dict(id="job", target="tray", digest="a" * 64, revision=1)
    observed = [dict(item, effect=e, source=r) for e, _, r in rows_at((1, 0, 0, 0))]
    examples = {"mis_scoped": {"expected": item, "rows": observed, "verdict": assess(item, observed)}}
    for name, h, rule, shape, n, alternatives in (
        ("one_shared", history, 0, "*UVV", 1, [["0123", "U"], ["0123", "V"]]),
        ("two_shared", history, 0, "*UVV", 2, [["0123", "UV"], ["0123", "VU"]]),
        ("stable_group", partial, 27, "UUVV", 1, [["0123", "U"], ["1023", "U"]]),
        ("split_group", partial, 27, "UVUV", 1, [["0123", "U"], ["1023", "V"]]),
        ("silent_swap", history, 0, "UVVV", 1, [["0123", "U"], ["1023", "V"]]),
    ):
        d = (n, 0, 0, 0)
        i = offsets[shape, d]
        examples[name] = dict(history=h, rule=rule, owners=shape, receipts=rows_at(d),
                              forecast=answers[rule][i:i+2], current_route_and_owners_by_id=alternatives)
    return json.dumps(examples, indent=2, sort_keys=True) + "\n"


def score():
    models = decode(json.loads((HERE / "rules.json").read_text()))
    answers = (HERE / "forecasts.txt").read_text().splitlines()
    counts = weights(models)
    offsets = {q: i * 2 for i, q in enumerate(catalog())}
    results, reversals = evaluate(models, answers, counts, offsets)
    return {"results.csv": results, "reversals.csv": reversals,
            "partitions.csv": table("rule candidates histories blocks total subsets",
                                    partitions(models, answers, counts, offsets)),
            "witnesses.json": examples(answers, offsets)}


if __name__ == "__main__":
    sys.stdout.write(score()[sys.argv[1]])
