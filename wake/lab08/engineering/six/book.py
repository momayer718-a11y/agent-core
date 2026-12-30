"""Outside accounting. The control rules never receive any comparison score."""

from collections import Counter, defaultdict
import csv
from io import StringIO

from world import clock, compare, encode, first_stop, summary


def csv_text(keys, rows):
    out = StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(keys.split() if type(keys) is str else keys)
    writer.writerows(rows)
    return out.getvalue()


def two(fields):
    return [name + s for s in "AB" for name in fields.split()]


METRICS = two("total worst late wait queue lag lagmax")
CHANGE = "saveA saveB slowA slowB harm gain joint clean".split()
RUN = ("id arm rule trace first_stop clear".split() + METRICS
       + [p + "_" + v for p in ("keep", "now") for v in CHANGE])


class Ledger:
    def __init__(self):
        self.dates = {}
        self.traces = {}
        self.runs = []

    def index(self, times):
        return self.dates.setdefault(clock(times), len(self.dates))

    def add(self, i, arm, rule, runs, focal, start):
        trial = runs[rule]
        entry = (i, arm, rule, self.traces.setdefault(encode(trial), len(self.traces)),
                 first_stop(trial[focal], start), max(side[-1].done for side in trial),
                 *summary(trial[0]), *summary(trial[1]), *compare(trial, runs["keep"]),
                 *compare(trial, runs["immediate"]))
        self.runs.append(entry)
        return dict(zip(RUN, entry, strict=True))

    def tables(self):
        return {"arrivals": csv_text("calendar arrivalA_arrivalB", enumerate(self.dates)),
                "traces": csv_text("trace wait_queue_lag_AB", enumerate(self.traces)),
                "runs": csv_text(RUN, self.runs)}


def group(rows, key_names, fields, groupings):
    counts = defaultdict(Counter)
    for row in rows:
        for key in groupings(row):
            counts[key].update({v: row[v] for v in fields})
            counts[key]["n"] += 1
    return csv_text([*key_names, "n", *fields],
                    ((*key, counts[key]["n"], *(counts[key][v] for v in fields))
                     for key in sorted(counts)))


def files(tag, parts):
    return {tag + "_" + n + ".csv": text for n, text in parts.items()}
