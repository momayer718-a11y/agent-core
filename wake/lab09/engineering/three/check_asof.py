"""Filter, group and compare. Exhaustive contrast with three faulty clocks."""

from collections import Counter, defaultdict
from csv import writer
from io import StringIO
from itertools import product
import json
import subprocess
import sys

from asof import snapshot


def reference(records, cutoff, variant="proper"):
    """Group before choosing a timestamp. Only valid rows enter this comparison."""
    by_source = defaultdict(list)
    for r in records:
        if variant == "event":
            visible = r["tick"] < cutoff
        elif variant == "inclusive":
            visible = r["seen"] <= cutoff
        else:
            visible = r["seen"] < cutoff
        if visible:
            by_source[r["source"]].append(r)
    out = {}
    for source in sorted(by_source):
        group = by_source[source]
        key = "seen" if variant == "last_arrival" else "tick"
        tick = max(r[key] for r in group)
        newest = [r for r in group if r[key] == tick]
        if len({r["value"] for r in newest}) != 1:
            return "conflict"
        out[source] = min(newest, key=lambda r: (r["seen"], r["tick"]))
    return out


def evaluate(rows, cutoff):
    try:
        result = snapshot(rows, cutoff)
    except ValueError:
        return "conflict"
    if list(result) != sorted(result):
        raise ValueError("source order")
    return result


def exhaustive():
    alphabet = [{"source": s, "tick": t, "seen": u, "value": v}
                for s, t in product(("A", "b"), (0, 1))
                for u in range(t, 3) for v in (-1, 1)]
    wrong = ("event", "inclusive", "last_arrival")
    witnesses = {}
    totals = Counter()
    buf = StringIO()
    out = writer(buf, lineterminator="\n")
    out.writerow(["length", "cutoff", "trials", "empty", "one", "two", "conflict", *wrong])
    for length in range(4):
        for cutoff in range(4):
            counts = Counter()
            for entries in product(alphabet, repeat=length):
                cells = list(entries)
                before = tuple(dict(r) for r in cells)
                truth = reference(cells, cutoff)
                actual = evaluate(cells, cutoff)
                if truth != actual or tuple(cells) != before:
                    raise ValueError((before, cutoff, truth, actual))
                state = "conflict" if truth == "conflict" else ("empty", "one", "two")[len(truth)]
                counts[state] += 1
                counts["trials"] += 1
                for variant in wrong:
                    value = reference(cells, cutoff, variant)
                    if value != truth:
                        counts[variant] += 1
                        if variant not in witnesses:
                            witnesses[variant] = {"records": cells, "cutoff": cutoff,
                                                  "proper": truth, "other": value}
            if counts["trials"] != 20**length:
                raise ValueError("wrong alphabet count")
            out.writerow([length, cutoff]+[counts[k] for k in (
                "trials", "empty", "one", "two", "conflict", *wrong)])
            totals.update(counts)
    if totals["trials"] != 33684 or set(witnesses) != set(wrong):
        raise ValueError("incomplete coverage")
    return buf.getvalue(), {"totals": dict(totals), "first_differences": witnesses}


CHILD = """
from asof import snapshot
import json, sys
data = json.load(sys.stdin)
try:
    result = snapshot(data["records"], data["cutoff"])
except ValueError:
    result = "conflict"
print(json.dumps(result))
"""


def restarts():
    # Two records collide at tick 2. Their replacement is not visible until cutoff 9.
    order = [("A", 6, 8, 4), ("B", 1, 11, -8), ("A", 2, 5, 0),
             ("A", 2, 3, 1), ("A", 6, 10, 4), ("B", 3, 4, -3)]
    events = [dict(zip(("source", "tick", "seen", "value"), r)) for r in order]
    checks = []
    for cutoff in (3, 4, 5, 6, 8, 9, 11, 12):
        payload = {"records": events, "cutoff": cutoff}
        proc = subprocess.run([sys.executable, "-B", "-S", "-c", CHILD], capture_output=True,
                              input=json.dumps(payload), text=True, check=True)
        observed = json.loads(proc.stdout)
        if proc.stderr or observed != reference(events, cutoff):
            raise ValueError("independent reopen failed")
        checks.append({"cutoff": cutoff, "result": observed})
    return {"records": events, "reads": checks}


def outputs():
    sheet, examples = exhaustive()
    examples["fresh"] = restarts()
    return {"projection.csv": sheet, "boundary.json": json.dumps(examples, indent=2)+"\n"}


if __name__ == "__main__":
    for title, data in outputs().items():
        print(title, len(data))
