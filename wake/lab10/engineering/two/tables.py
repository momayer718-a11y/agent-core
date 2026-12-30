"""Deterministic CSV storage and counts. Computation is in memory."""

import csv
from collections import Counter, defaultdict
from io import StringIO

from line import development, shifts


def dump(rows):
    rows = iter(rows)
    first = next(rows)
    buffer = StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(first), lineterminator="\n")
    writer.writeheader()
    writer.writerow(first)
    writer.writerows(rows)
    return buffer.getvalue().encode("ascii")


def load(data):
    return csv.DictReader(StringIO(data.decode("ascii")))


def choices(text):
    return set(text.split("|")) - {"-"}


def sources(text):
    return {pair[0] for pair in choices(text)}


def dev_counts(records):
    stats = defaultdict(Counter)
    for row in records:
        label = row["source"]
        truth = label + str(row["lag"])
        group = "cut" if row["tail"] != "-" or row["pending"] else "closed"
        for rule in ("parallel_fixed", "fixed", "drain", "prefix", "known"):
            keys = ("all",) if rule == "parallel_fixed" else ("all", group)
            options = choices(row[rule])
            names = sources(row[rule])
            for part in keys:
                c = stats[rule, part]
                c.update(worlds=1, options=len(options), none=not names,
                         true_only=names == {label}, false_only=len(names) == 1 and label not in names,
                         either=len(names) == 2, misses=label not in names,
                         single_option=len(options) == 1,
                         absent_pair=int(rule != "fixed" and truth not in options))
    for (rule, part), counts in sorted(stats.items()):
        if rule == "fixed":
            counts["absent_pair"] = "NA"
        yield dict(rule=rule, part=part, **counts)


def shift_counts(records):
    for key in ("direct", "A_split", "B_split"):
        stats = Counter(row[key] for row in records)
        for t in range(-1, 12):
            yield dict(condition=key, first_difference=t, words=stats[t])


def build():
    records = list(development())
    aligned = list(shifts())
    if len(records) != 7688 or len(aligned) != 4096:
        raise ValueError("incomplete development set")
    return {"development.csv": dump(records), "dev_counts.csv": dump(dev_counts(records)),
            "shifts.csv": dump(aligned), "shift_counts.csv": dump(shift_counts(aligned))}
