"""Compute holdout outcomes by absolute dates and compare all published scores."""

from collections import Counter, defaultdict

from check_line import PORTS, calendar, flags, rows, match

RULES = ("current", "vote", "recent", "work", "restart", "quiet", "matched")
PAIRS = (("current", "work"), ("vote", "work"), ("recent", "work"), ("restart", "work"),
         ("work", "quiet"), ("matched", "quiet"))


def summaries(path, columns, expected):
    for row in rows(path):
        key = tuple(row.pop(name) for name in columns)
        want = expected.pop(key)
        match(tuple(map(int, row.values())), want, key)
    match(expected, {}, path)


def totals(patterns):
    all_marks = sum(patterns.values()) * 3
    solved = sum(count * word.count("c") for word, count in patterns.items())
    omitted = sum(count * word.count("u") for word, count in patterns.items())
    wrong = all_marks - solved - omitted
    errors = sum(n for word, n in patterns.items() if "w" in word)
    return all_marks, solved, wrong, omitted, patterns["ccc"], errors, patterns["uuu"]


def check():
    aggregates = defaultdict(Counter)
    effects = defaultdict(Counter)
    cuts = Counter()
    silence = Counter()
    count = 0
    for pred, actual in zip(rows("predictions.csv"), rows("outcomes.csv"), strict=True):
        count += 1
        key, word, group = (pred[k] for k in ("panel", "word", "group"))
        expected = {"group": group, "panel": key, "word": word}
        order, watched, lag = PORTS[key]
        for setting, priority, extra in (("base", order, False),
                                         ("reverse", "AB".replace(order, ""), False),
                                         ("hidden", order, True)):
            done, _, waiting = calendar(word, priority, extra)
            observed = flags(done, watched, int(lag))
            pending = done[7] == watched and lag == "1"
            expected[setting] = observed
            expected[setting+"_done"] = done
            expected[setting+"_tail"] = waiting
            expected[setting+"_pending"] = str(int(pending))
            cuts[setting] += pending or waiting != "-"
            codes = {}
            for method in RULES:
                mark = "".join("c" if pred[method][t] == observed[t] else
                               ("u" if pred[method][t] == "?" else "w") for t in (5, 6, 7))
                codes[method] = mark
                aggregates[group, setting, method, key][mark] += 1
            for before, after in PAIRS:
                changes = [x + y for x, y in zip(codes[before], codes[after], strict=True)]
                effects[group, setting, before, after].update(changes)
        match(actual, expected, (key, word))
        match(pred["work"], pred["matched"], "volume control")
        match(pred["vote"], pred["restart"], "current vote vs erased")
        for t in (5, 6, 7):
            if pred["quiet"][t] == "?":
                silence[actual["base"][t] == actual["reverse"][t]] += 1
    match(count, 26880, "holdout size")
    match(dict(cuts), {"base": 18900, "reverse": 18900, "hidden": 24024}, "unfinished")
    match(dict(silence), {True: 17048, False: 36696}, "abstentions")
    summaries("panels.csv", ("group", "condition", "method", "panel"),
              {key: totals(v) for key, v in aggregates.items()})
    grouped = defaultdict(Counter)
    for (group, setting, method, _), values in aggregates.items():
        grouped[group, setting, method] += values
        grouped["all", setting, method] += values
    summaries("scores.csv", ("group", "condition", "method"),
              {key: totals(v) for key, v in grouped.items()})
    for (_, setting, before, after), numbers in list(effects.items()):
        effects["all", setting, before, after] += numbers
    summaries("paired.csv", ("group", "condition", "before", "after"),
              {key: tuple(values[a+b] for a in "cwu" for b in "cwu") for key, values in effects.items()})
    print("independent 26880 outcomes, 3 conditions, 7 methods and paired scores", flush=True)


if __name__ == "__main__":
    check()
