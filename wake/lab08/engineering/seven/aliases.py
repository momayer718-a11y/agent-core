"""Opposing ideal choices for unlabelled observations, counted by position."""

from collections import defaultdict
import csv
from io import StringIO

from archive import Sheet


def conflicts(data, tag):
    def read(k):
        return csv.DictReader(StringIO(data[tag + "_" + k + ".csv"]))

    head = Sheet("view pos rows groups mixed affected errors wait_id free_id")
    plans = [tuple(tuple(map(int, s.split(".")[4:])) for s in r["starts_ready_meters"].split("/"))
             for r in read("journeys")]
    paths = [tuple((int(s[0]), 2 + int(s[2])) for s in r["wait_press_collection"].split("/"))
             for r in read("traces")]
    cases = list(read("cases"))
    runs = {(r["id"], r["rule"]): int(r["tape"]) for r in read("runs")}
    families = defaultdict(lambda: defaultdict(lambda: [[], []]))
    for r in cases:
        x = plans[int(r["plan"])]
        for j, want in enumerate(r["target"]):
            index = len(x) - 5 + j
            key = x[index]
            i = r["id"]
            families["now", j][key][int(want)].append(i)
            for policy in ("keep", "link"):
                path = paths[runs[i, policy]]
                prior = x[:index + 1], path[:index]
                families[policy, j][prior][int(want)].append(i)
    for (policy, j), d in sorted(families.items()):
        mixed = [(w, f) for f, w in d.values() if f and w]
        first = (mixed[0][0][0], mixed[0][1][0]) if mixed else ("", "")
        head.append(policy, j, len(cases), len(d), len(mixed),
                    sum(len(w) + len(f) for w, f in mixed),
                    sum(min(len(w), len(f)) for w, f in mixed), *first)
    return head.text()
