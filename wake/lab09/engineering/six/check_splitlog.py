"""Independent finite oracle, wrong alternatives, and isolated reopens."""

from collections import Counter
import csv
from io import StringIO
from itertools import product
import json
import subprocess
import sys

from splitlog import asof


def identity(row):
    return row["arm"], row["id"], row["kind"]


def reason(rows):
    # The finite alphabet and the reopens already use valid individual rows.
    pairs = [(a, b) for j, b in enumerate(rows) for a in rows[:j]]
    if any(a["seen"] > b["seen"] for a, b in pairs):
        return "order"
    if any(identity(a) == identity(b) for a, b in pairs):
        return "duplicate"
    return "valid"


def collect(rows):
    return {arm: {job: {e["kind"]: [e["value"], e["seen"]] for e in rows
                        if (e["arm"], e["id"]) == (arm, job)}
                  for job in sorted({e["id"] for e in rows if e["arm"] == arm})}
            for arm in ("left", "right")}


def exhaust():
    alphabet = [dict(arm=arm, id=job, kind=k, value=3 if k == "wait" and v else v, seen=2*v)
                for arm, job, k, v in product(("left", "right"), ("a", "b"),
                                               ("arrive", "wait", "send", "done", "known"),
                                               (0, 1))]
    header = "inputs valid order duplicate inclusive by_value wait_as_time by_job global_key prefix"
    buffer = StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["length", "before", *header.split()])
    total, examples = Counter(), {}
    for n in range(4):
        counts = [Counter() for _ in range(4)]
        for seq in product(alphabet, repeat=n):
            rows = list(seq)
            kind = reason(rows)
            for cut, c in enumerate(counts):
                c["inputs"] += 1
                c[kind] += 1
                try:
                    actual = asof(rows, cut)
                except ValueError:
                    actual = "invalid"
                visible = [e for e in rows if e["seen"] < cut]
                want = collect(visible) if kind == "valid" else "invalid"
                assert actual == want
                if kind == "valid":
                    alternatives = {
                        "inclusive": collect([e for e in rows if e["seen"] <= cut]),
                        "by_value": collect([e for e in rows if e["value"] < cut]),
                        "wait_as_time": "invalid" if any(e["value"] > e["seen"]
                                                         for e in rows) else want,
                        "by_job": "invalid" if len({identity(e)[:2] for e in rows}) < n else want,
                        "global_key": "invalid" if len({identity(e)[1:] for e in rows}) < n else want}
                else:
                    alternatives = {"prefix": collect(visible) if reason(visible) == "valid"
                                    else "invalid"}
                for key, answer in alternatives.items():
                    if answer != want:
                        c[key] += 1
                        examples.setdefault(key, dict(events=rows, before=cut,
                                                      expected=want, mistaken=answer))
        for cut, c in enumerate(counts):
            assert c["inputs"] == 40**n
            total.update(c)
            writer.writerow([n, cut, *(c[k] for k in header.split())])
    assert total["inputs"] == 262564 and len(examples) == 6
    return buffer.getvalue(), {"counts": dict(total), "examples": examples}


FIELDS = ("arrive", "wait", "send", "done", "known")
CHILD = """
import json, sys
from splitlog import asof
events, cut = json.load(sys.stdin)
try:
    result = asof(events, cut)
except ValueError:
    result = "invalid"
print(json.dumps(result, sort_keys=True))
"""


def check_question(result):
    """Separate the two observed choices from a later view of the earlier return."""
    if result == "invalid":
        return "invalid"
    action = []
    returned = []
    for arm in ("left", "right"):
        old = result[arm].get("a", {})
        current = result[arm].get("b", {})
        if "arrive" not in current or "wait" not in current:
            return {"actions": None, "returned": None}
        action.append(current["wait"][0])
        if set(old) == set(FIELDS):
            returned.append(old["known"][0] <= current["arrive"][0])
    return {"actions": action, "returned": returned if len(returned) == 2 else None}


def reopens():
    raw = {"left": [[0, 1, 1, 2, 2], [3, 0, 3, 4, 4]],
           "right": [[0, 1, 1, 2, 4], [3, 1, 4, 5, 5]]}
    stream = []
    for arm, pair in raw.items():
        for job, record in zip("ab", pair, strict=True):
            a, w, s, d, k = record
            assert a+w <= s < d <= k
            for kind, value in zip(FIELDS, record, strict=True):
                seen = a if kind == "wait" else value
                if (arm, job, kind) == ("right", "a", "known"):
                    seen = 12
                stream.append(dict(arm=arm, id=job, kind=kind, value=value, seen=seen))
    stream.sort(key=lambda r: r["seen"])
    ties = sorted(stream[::-1], key=lambda e: e["seen"])
    cases = [("cut", stream, t) for t in (0, 1, 2, 3, 4, 5, 6, 12, 13)]
    cases += [("reopen", stream, 4), ("ties", ties, 4), ("bad_order", stream[::-1], 0),
              ("late_duplicate", stream+[stream[-1]], 4), ("never_arrived", stream[:-1], 100)]
    reads = []
    for name, rows, cut in cases:
        call = subprocess.run([sys.executable, "-B", "-S", "-c", CHILD],
                              input=json.dumps([rows, cut]), capture_output=True, text=True,
                              check=True)
        output = json.loads(call.stdout)
        expected = collect([r for r in rows if r["seen"] < cut]) if reason(rows) == "valid" else "invalid"
        assert output == expected and not call.stderr
        reads.append(dict(name=name, before=cut, order=[stream.index(r) for r in rows],
                          result=output, view=check_question(output)))
    assert reads[4]["result"] == reads[9]["result"] == reads[10]["result"]
    assert reads[4]["view"] == reads[7]["view"] == reads[-1]["view"] == {
        "actions": [0, 1], "returned": None}
    assert reads[8]["view"] == {"actions": [0, 1], "returned": [True, False]}
    return {"jobs": raw, "stream": stream, "reads": reads}


def outputs():
    summary, witnesses = exhaust()
    witnesses["reopens"] = reopens()
    return {"projection.csv": summary,
            "receipts.json": json.dumps(witnesses, sort_keys=True, indent=2)+"\n"}
