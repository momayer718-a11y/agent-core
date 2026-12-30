"""Exhaustive comparison by direct filters and a separate JSON round trip."""

from collections import Counter
import csv
from io import StringIO
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

from localpast import prefixes


def brute(jobs, times):
    result = {}
    for k in sorted(jobs):
        owner, now = jobs[k][:2]
        own = [key for key in jobs if jobs[key][0] == owner]
        arrivals = sorted((jobs[key][1], key) for key in own if jobs[key][1] <= now)
        finished = sorted((times[key][2], key) for key in own if times[key][2] <= now)
        result[k] = {"arrived": [name for _, name in arrivals],
                     "returned": [name for _, name in finished]}
    return result


def csv_text(header, rows):
    out = StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return out.getvalue()


def census():
    pool = [None]
    for name, t, outside, wait, cost in product("qX", range(3), range(2), range(2), (1, 2)):
        start = t + outside + wait
        pool.append(([name, t, cost, 0], [t + outside, start, start + cost]))
    counts = [Counter() for _ in range(4)]
    for rows in product(pool, repeat=3):
        pair = {k: entry for k, entry in zip("q02", rows) if entry is not None}
        jobs = {k: v[0] for k, v in pair.items()}
        times = {k: pair[k][1] for k in reversed(pair)}
        want = brute(jobs, times)
        got = prefixes(jobs, times)
        if list(got.items()) != list(want.items()):
            raise ArithmeticError("prefix disagreement")
        group = counts[len(jobs)]
        group["cases"] += 1
        for name, detail in want.items():
            tick = jobs[name][1]
            group["arrived"] += len(detail["arrived"])
            group["returned"] += len(detail["returned"])
            group["other_same_tick"] += sum(j != name and jobs[j][1] == tick
                                             for j in detail["arrived"])
            group["return_on_tick"] += sum(times[j][2] == tick for j in detail["returned"])
    header = "cases arrived returned other_same_tick return_on_tick".split()
    if sum(r["cases"] for r in counts) != 117649:
        raise ArithmeticError("incomplete grid")
    return csv_text(["jobs", *header], ([n, *(r[h] for h in header)] for n, r in enumerate(counts)))


READER = """
import json
import sys
sys.path.insert(0, sys.argv[1])
from localpast import prefixes
answers = []
for jobs, times in json.load(sys.stdin):
    try:
        answers.append(list(prefixes(jobs, times).items()))
    except ValueError:
        answers.append("rejected")
print(json.dumps(answers))
"""


def reopen():
    top = 2 ** 63 - 1
    job = {"b": ["x", 1, 1, 0], "Y": ["x", 0, 1, 0], "a": ["x", 1, 3, 0]}
    time = {"b": [4, 4, 5], "a": [1, 1, 4], "Y": [0, 0, 1]}
    valid = {"empty": ({}, {}), "tie": (job, time),
             "second": (job | {"Y": ["Y", 0, 1, 0]}, time),
             "top": ({"j": ["j", 0, top, top]}, {"j": [0, 0, top]})}
    rejected = {"bool": (job, time | {"Y": [False, 0, 1]}),
                "missing": (job, {}), "work": (job, time | {"a": [1, 1, 3]}),
                "shape": (job | {"b": ["x", 1, 1, 0, 0]}, time),
                "range": (job | {"a": ["x", 1, 3, top + 1]}, time),
                "submit": (job, time | {"b": [0, 1, 2]})}
    batch = valid | rejected
    wanted = [list(brute(*batch[key]).items()) if key in valid else "rejected" for key in batch]
    for reverse in (False, True):
        values = [[dict(reversed(tuple(d.items()))) if reverse else d for d in row]
                  for row in batch.values()]
        p = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", READER,
                            str(Path(__file__).resolve().parent)], text=True, check=True,
                           capture_output=True, input=json.dumps(values))
        if p.stderr or json.loads(p.stdout) != json.loads(json.dumps(wanted)):
            raise ArithmeticError("reader disagreement")
    return csv_text(["case", "expected", "processes"],
                    ([k, "valid" if k in valid else "rejected", 2] for k in batch))


if __name__ == "__main__":
    print(census(), end="")
    print(reopen(), end="")
