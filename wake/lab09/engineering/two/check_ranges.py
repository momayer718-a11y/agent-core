"""Independent small-domain enumeration and fresh-process coverage examples."""

from csv import writer
from io import StringIO
from itertools import product
import json
import subprocess
import sys

from ranges import gaps


def slow(totals, seen):
    # Safe only on the small comparison domain.
    result = {}
    for name in sorted(totals):
        out = []
        for i in range(1, totals[name]+1):
            if {"source": name, "position": i} in seen:
                continue
            if out and out[-1][-1] == i-1:
                out[-1][-1] += 1
            else:
                out.append([i, i])
        result[name] = out
    return result


def compare():
    buf = StringIO()
    table = writer(buf, lineterminator="\n")
    table.writerow(("total_a", "total_b", "length", "checks", "complete",
                    "with_duplicates", "intervals", "missing_positions"))
    for a, b in product(range(5), repeat=2):
        totals = {"b": b, "a": a}
        alphabet = [(s, i) for s, n in totals.items() for i in range(1, n+1)]
        for length in range(5):
            checks = complete = repeated = intervals = missing = 0
            for sequence in product(alphabet, repeat=length):
                seen = [{"source": s, "position": i} for s, i in sequence]
                before = json.dumps([totals, seen])
                expected = slow(totals, seen)
                result = gaps(totals, seen)
                if (list(result) != ["a", "b"] or result != expected
                        or before != json.dumps([totals, seen])):
                    raise ValueError((a, b, sequence, expected, result))
                checks += 1
                complete += not any(result.values())
                repeated += len(set(sequence)) < length
                intervals += sum(map(len, result.values()))
                missing += sum(y-x+1 for parts in result.values() for x, y in parts)
            if checks != (a+b)**length:
                raise ValueError("incomplete enumeration")
            table.writerow([a, b, length, checks, complete, repeated, intervals, missing])
    return buf.getvalue()


CHILD = """
import json, sys
from ranges import gaps
job = json.load(sys.stdin)
try:
    value = gaps(job["totals"], job["seen"])
except ValueError:
    value = "invalid"
print(json.dumps(value))
"""


def restart():
    totals = {"right": 2, "empty": 0, "left": 5}
    partial = [("left", 5), ("right", 1), ("left", 1)]
    late = [("left", 3)]
    rest = [("left", 4), ("right", 2), ("left", 2)]
    fixed = partial+late+rest
    records = []
    for name, events in [("partial", partial), ("late", partial+late),
                         ("replayed", partial+late*3), ("complete", fixed),
                         ("reread", fixed*2), ("out_of_plan", fixed+[("other", 1)]),
                         ("overflow", fixed+[("right", 3)])]:
        rows = [{"source": s, "position": p} for s, p in events]
        job = {"totals": totals, "seen": rows}
        answer = subprocess.run([sys.executable, "-B", "-S", "-c", CHILD],
                                input=json.dumps(job), text=True, check=True, capture_output=True)
        decoded = json.loads(answer.stdout)
        expected = "invalid" if name in ("out_of_plan", "overflow") else slow(totals, rows)
        if decoded != expected or answer.stderr:
            raise ValueError((name, expected, decoded))
        records.append({"case": name, "inputs": job, "gaps": decoded})

    # Both deliveries project to the same positions. Their effects differ.
    projections = []
    for effects in (("e1", "e1"), ("e1", "e2")):
        raw = [{"source": s, "position": 1, "effect": e}
               for s, e in zip(("left", "right"), effects, strict=True)]
        seen = [{"source": x["source"], "position": x["position"]} for x in raw]
        projections.append({"raw": raw, "effect_count": len(set(effects)),
                            "gaps": gaps({"left": 1, "right": 1}, seen)})
    if projections[0]["gaps"] != projections[1]["gaps"] or any(projections[0]["gaps"].values()):
        raise ValueError("projection comparison failed")
    return json.dumps({"restarts": records, "same_positions": projections}, indent=2)+"\n"


def outputs():
    return {"coverage.csv": compare(), "restart.json": restart()}


if __name__ == "__main__":
    for name, content in outputs().items():
        print(name, len(content))
