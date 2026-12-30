"""Pairwise oracle on well-shaped, globally distinct synthetic events."""

from collections import Counter
from csv import writer
from io import StringIO
from itertools import combinations, product
import json
import subprocess
import sys

from chronicle import as_seen


def validity(entries):
    """Classify by any preceding marker on the same stream, not an online maximum."""
    if any(a["seen"] > b["seen"] for a, b in combinations(entries, 2)):
        return "inversion"
    for a, b in combinations(entries, 2):
        if a["op"] in ("seal", "close") and a.get("source") == b.get("source"):
            if b["tick"] <= a["tick"]:
                return "barrier"
    return "valid"


def projection(entries):
    takes = {r["id"]: r["tick"] for r in entries if r["op"] == "take"}
    releases = {r["id"]: [r["source"], r["tick"]] for r in entries if r["op"] == "release"}
    names = {r["source"] for r in entries if r["op"] == "seal"}
    complete = {s: max(r["tick"] for r in entries if r["op"] == "seal" and r["source"] == s)
                for s in names}
    end = max((r["tick"] for r in entries if r["op"] == "close"), default=-1)
    return dict(takes=takes, releases=releases, through=complete, take_through=end)


def alphabet():
    for op, src in (("take", ""), ("close", ""), ("release", "A"), ("seal", "A"),
                    ("release", "B"), ("seal", "B")):
        for t, s in ((0, 0), (0, 1), (1, 1)):
            r = dict(tick=t, seen=s, op=op)
            if src:
                r["source"] = src
            yield r


def case(rows, cutoff):
    try:
        return as_seen(rows, cutoff)
    except ValueError:
        return "invalid"


def exhaustive():
    names = "trials valid inversion barrier by_tick inclusive prefix_only".split()
    table = StringIO()
    out = writer(table, lineterminator="\n")
    out.writerow(["length", "before", *names])
    examples, summary = {}, Counter()
    for length in range(5):
        counts = [Counter() for _ in range(3)]
        for letters in product(tuple(alphabet()), repeat=length):
            entries = [item | {"id": name} for item, name in zip(letters, "zyxa")]
            kind = validity(entries)
            for cut, c in enumerate(counts):
                c["trials"] += 1
                c[kind] += 1
                prefix = [r for r in entries if r["seen"] < cut]
                wanted = projection(prefix) if kind == "valid" else "invalid"
                result = case(entries, cut)
                if wanted != result:
                    raise ValueError((entries, cut, wanted, result))
                if kind == "valid":
                    for k in ("takes", "releases", "through"):
                        assert list(result[k]) == sorted(result[k])
                    other = {"by_tick": projection([r for r in entries if r["tick"] < cut]),
                             "inclusive": projection([r for r in entries if r["seen"] <= cut])}
                else:
                    other = {"prefix_only": projection(prefix) if validity(prefix) == "valid"
                             else "invalid"}
                for key, bad in other.items():
                    if bad != wanted:
                        c[key] += 1
                        examples.setdefault(key, dict(events=entries, before=cut,
                                                       expected=wanted, mistaken=bad))
        for cut, c in enumerate(counts):
            assert c["trials"] == 18**length
            out.writerow([length, cut]+[c[k] for k in names])
            summary.update(c)
    assert summary["trials"] == 333453
    return table.getvalue(), {"totals": dict(summary), "first": examples}


CHILD = """
import json, sys
from chronicle import as_seen
rows, cutoff = json.load(sys.stdin)
try:
    print(json.dumps(as_seen(rows, cutoff)))
except ValueError:
    print(json.dumps("invalid"))
"""


def fresh():
    raw = [
        ("take", "t2", 4, 4, None),
        ("release", "r1", 3, 5, "A"),
        ("take", "t1", 1, 6, None),
        ("close", "c1", 1, 6, None),
        ("release", "r2", 6, 7, "A"),
        ("seal", "s1", 6, 7, "A"),
        ("release", "r3", 2, 9, "B"),
        ("seal", "s2", 2, 9, "B"),
        ("close", "c2", 7, 9, None),
    ]
    events = [dict(op=op, id=eid, tick=t, seen=s) | ({"source": src} if src else {})
              for op, eid, t, s, src in raw]
    cases = []
    for label, batch, cut in ([(f"cut{c}", events, c) for c in (4, 5, 6, 7, 8, 9, 10)]
                              + [("take_order", events[:2]+events[3:1:-1]+events[4:], 5),
                                 ("release_order", events[:4]+events[5:3:-1]+events[6:], 10),
                                 ("reread", events, 10)]):
        run = subprocess.run([sys.executable, "-B", "-S", "-c", CHILD],
                             input=json.dumps([batch, cut]), text=True, check=True, capture_output=True)
        result = json.loads(run.stdout)
        expected = (projection([r for r in batch if r["seen"] < cut])
                    if validity(batch) == "valid" else "invalid")
        assert expected == result and not run.stderr
        cases.append({"name": label, "order": [r["id"] for r in batch], "before": cut, "view": result})
    return {"events": events, "reads": cases}


def outputs():
    sheet, evidence = exhaustive()
    evidence["reopens"] = fresh()
    return {"chronicle.csv": sheet,
            "reopens.json": json.dumps(evidence, sort_keys=True, indent=2)+"\n"}


if __name__ == "__main__":
    print(outputs()["chronicle.csv"], end="")
