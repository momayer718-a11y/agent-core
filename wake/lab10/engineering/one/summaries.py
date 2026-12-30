"""Fixed denominators and paired comparisons for the feeder tables."""

import csv
from collections import Counter, defaultdict
from io import StringIO


def unpack(data):
    yield from csv.DictReader(StringIO(data.decode("ascii")))


def pack(group_fields, result_fields, values):
    columns = group_fields.split() + result_fields.split()
    target = StringIO()
    writer = csv.writer(target, lineterminator="\n")
    writer.writerow(columns)
    for key, stats in sorted(values.items()):
        writer.writerow([*key, *(stats[name] for name in result_fields.split())])
    return target.getvalue().encode("ascii")


def pair(stats, left, right):
    stats["worlds"] += 1
    stats["before"] += left
    stats["after"] += right
    stats["gain"] += not left and right
    stats["loss"] += left and not right
    stats["kept"] += left and right
    stats["neither"] += not left and not right


def build(files):
    scores, fits, transitions = (defaultdict(Counter) for _ in range(3))
    last = {}
    for q in range(4, 0, -1):
        current = {}
        for row in unpack(files[f"worlds{q}.csv"]):
            lag = row["lag"]
            truth = set(row["wired"])
            for rule in ("co", "strict", "busy_co", "busy_strict"):
                found = set(row[rule]) - {"-"}
                exact = found == truth
                for level in (str(q), "all"):
                    s = scores[level, lag, rule]
                    s.update(worlds=1, wired_edges=len(truth), true_edges=len(found & truth),
                             false_edges=len(found - truth), missed_edges=len(truth - found),
                             exact=exact, empty=not found, any_false=bool(found - truth),
                             any_miss=bool(truth - found), only_false=bool(found) and not found & truth)
                key = (row["periods"], lag, row["wired"], rule)
                current[key] = exact
                if q < 4:
                    pair(transitions[f"q{q+1}_to_q{q}", lag, rule], last[key], exact)
                if rule.startswith("busy_"):
                    original = rule[5:]
                    pair(transitions[f"q{q}_drop_idle", lag, original],
                         row[original] == row["wired"], exact)
            for model in ("now", "both"):
                count = int(row[model + "_count"])
                forced = set(row[model + "_must"]) - {"-"}
                for level in (str(q), "all"):
                    s = fits[level, lag, model]
                    s.update(worlds=1, impossible=count == 0, unique=count == 1,
                             multiple=count > 1, unique_correct=count == 1 and forced == truth,
                             unique_wrong=count == 1 and forced != truth,
                             must_true=len(forced & truth), must_false=len(forced - truth),
                             unique_correct_strict_diff=(count == 1 and forced == truth and
                                                         row["strict"] != row["wired"]))
        last = current
    return {
        "scores.csv": pack("q lag rule", "worlds wired_edges true_edges false_edges missed_edges "
                           "exact empty any_false any_miss only_false", scores),
        "fits.csv": pack("q lag model", "worlds impossible unique multiple unique_correct "
                         "unique_wrong must_true must_false unique_correct_strict_diff", fits),
        "pairs.csv": pack("comparison lag rule", "worlds before after gain loss kept neither",
                          transitions),
    }
