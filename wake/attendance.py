"""Independently reconcile the public actions with the redacted session counts.

No visitor, private directory, network connection or job execution is needed.
Count a tool command separately from the one or more operations it requests.
"""
from collections import Counter
from pathlib import Path
import csv
import json
import sys

HERE = Path(__file__).resolve().parent
COUNTS = {"07":17, "08":16, "09":16, "10":16, "11":24}
FIELDS = ("starts", "ring", "forced", "first", "second", "third")


def load(p):
    return json.loads(p.read_text("utf-8"))


def csv_rows(f):
    with f.open(encoding="utf-8", newline="") as h:
        return list(csv.DictReader(h))


def rows(p):
    return [json.loads(s) for s in p.read_text(encoding="utf-8").splitlines() if s]


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def collect(base):
    a07 = {}
    for file in FIELDS:
        batch = load(base / "lab07" / (file + ".json"))
        require(not (a07.keys() & batch.keys()), "repeated 07 key")
        a07.update(batch)
    a08 = rows(base / "lab08" / "visits.jsonl")
    a09 = sum((csv_rows(base / "lab09" / f"visit{i}.csv") for i in range(1, 5)), [])
    a10 = csv_rows(base / "lab10" / "visits.csv")
    a11 = rows(base / "lab11" / "visits.jsonl")
    return a07, a08, a09, a10, a11


def replay(data, access):
    a07, a08, a09, a10, a11 = data
    s07 = [" ".join(v["commands"]) for v in a07.values()]
    s08 = []
    for v in a08:
        sides = {"31":"东西","72":"西东"}[v["cell"][:2]]
        sequence = [{"T":sides[0],"O":sides[1]}[step] for step in v["path"]]
        s08.append(" ".join(["看"] + sequence))
    s09 = [v["flip"] for v in a09]  # Initial read carries no action argument.
    s10 = [v["a1"] + " " + v["a2"] for v in a10]
    s11 = [" ".join(a[0] for a in v["actions"]) for v in a11]
    report = {}
    require(set(access) == set(COUNTS), "line roster")
    for k, seqs in zip(COUNTS, (s07,s08,s09,s10,s11)):
        a = access[k]
        require(a["seats"] == a["finished"] == a["unique_entry_count"] ==
                len(seqs) == COUNTS[k] and a["all_returned"] and
                a["one_entry_per_seat"], f"{k} attendance")
        require(a["commands"] == a["scoped"] and not a["nonzero_exit"]
                and not a["other_tool_kinds"], f"{k} command scope")
        require(Counter(seqs) == a["anonymous_sequences"], f"{k} action census")
        report[k] = dict(visits=len(seqs), distinct_sequences=len(set(seqs)),
                         shell_commands=a["commands"])
    return report


if __name__ == "__main__":
    # An alternate directory can contain separately checked out labNN folders.
    base = Path(sys.argv[1]) if len(sys.argv) == 2 else HERE
    print(json.dumps(replay(collect(base), load(HERE / "ACCESS.json")), indent=2))
