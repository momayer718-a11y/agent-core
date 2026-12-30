"""Independent finite oracle on well-shaped events and a delayed last receipt."""

from collections import Counter
from csv import writer
from io import StringIO
from itertools import combinations, product
import json
import subprocess
import sys

from twostream import as_seen


def classify(rows):
    if any(a["seen"] > b["seen"] for a, b in combinations(rows, 2)):
        return "order"
    if any((a["arm"], a["id"]) == (b["arm"], b["id"]) for a, b in combinations(rows, 2)):
        return "duplicate"
    return "valid"


def select(rows):
    return {arm: {r["id"]: r["times"] for r in rows if r["arm"] == arm}
            for arm in ("base", "trial")}


def trial(rows, before):
    try:
        return as_seen(list(rows), before)
    except ValueError:
        return "invalid"


def exhaust():
    alphabet = [dict(arm=label, id=name, times=[s, t, u], seen=v)
                for label, name, (s, t, u, v) in product(
                    ("base", "trial"), ("z", "a"),
                    ((0, 0, 1, 1), (0, 0, 1, 2), (0, 1, 2, 2), (1, 1, 2, 2)))]
    output = StringIO()
    table = writer(output, lineterminator="\n")
    columns = "cases valid order duplicate inclusive completion global_id suffix".split()
    table.writerow(["length", "before", *columns])
    totals = Counter()
    witnesses = {}
    for length in range(5):
        groups = [Counter() for _ in range(4)]
        for rows in product(alphabet, repeat=length):
            kind = classify(rows)
            for cutoff, counts in enumerate(groups):
                counts["cases"] += 1
                counts[kind] += 1
                got = trial(rows, cutoff)
                prefix = [r for r in rows if r["seen"] < cutoff]
                if kind == "valid":
                    expected = select(prefix)
                    assert got == expected
                    for result in got.values():
                        assert list(result) == sorted(result)
                    alternatives = {
                        "inclusive": select([r for r in rows if r["seen"] <= cutoff]),
                        "completion": select([r for r in rows if r["times"][2] < cutoff]),
                        "global_id": ("invalid" if len({r["id"] for r in rows}) != length
                                      else expected)}
                else:
                    expected = "invalid"
                    assert got == expected
                    alternatives = {"suffix": (select(prefix) if classify(prefix) == "valid"
                                                else "invalid")}
                for key, guess in alternatives.items():
                    if guess != expected:
                        counts[key] += 1
                        witnesses.setdefault(key, dict(events=rows, before=cutoff,
                                                        expected=expected, mistaken=guess))
        for cut, counts in enumerate(groups):
            assert counts["cases"] == 16**length
            totals.update(counts)
            table.writerow([length, cut]+[counts[k] for k in columns])
    assert totals["cases"] == 279620
    return output.getvalue(), {"totals": dict(totals), "counterexamples": witnesses}


CHILD = """
import json, sys
from twostream import as_seen
stream, cut = json.load(sys.stdin)
try:
    answer = as_seen(stream, cut)
except ValueError:
    answer = "invalid"
print(json.dumps(answer, sort_keys=True))
"""


def fresh():
    # Two parties with two jobs each. The last trial job is complete at 17,
    # but its receipt does not arrive until 22.
    jobs = {side+str(i): [side, 10*i, 2, 4] for side in "ab" for i in (0, 1)}
    rows = [dict(arm=arm, id=key, times=times, seen=seen)
            for arm, key, times, seen in [
                ("trial", "b0", [0, 0, 2], 2), ("trial", "a0", [0, 0, 2], 2),
                ("base", "a0", [0, 2, 4], 4), ("base", "b0", [0, 2, 4], 4),
                ("base", "b1", [10, 10, 12], 12), ("trial", "a1", [10, 10, 12], 12),
                ("base", "a1", [10, 10, 12], 12), ("trial", "b1", [10, 15, 17], 22)]]
    variants = [("cut", rows, b) for b in (0, 2, 3, 4, 5, 12, 13, 18, 22, 23)]
    variants += [("reopen", rows, 5), ("ties", rows[1::-1]+rows[2:], 5),
                 ("out_of_order", rows[:4]+rows[-1:]+rows[4:-1], 3),
                 ("repeat", rows+rows[-1:], 5)]
    results = []
    for name, events, cut in variants:
        run = subprocess.run([sys.executable, "-S", "-B", "-c", CHILD], text=True, check=True,
                             input=json.dumps([events, cut]), capture_output=True)
        got = json.loads(run.stdout)
        expected = (select([r for r in events if r["seen"] < cut])
                    if classify(events) == "valid" else "invalid")
        assert got == expected and not run.stderr
        results.append(dict(name=name, index=[rows.index(e) for e in events],
                            before=cut, result=got))
    assert results[4]["result"] == results[10]["result"] == results[11]["result"]
    assert results[7]["result"] == results[8]["result"] != results[9]["result"]
    return dict(jobs=jobs, events=rows, reads=results)


def outputs():
    counts, record = exhaust()
    record["example"] = fresh()
    return {"receipts.csv": counts, "reopens.json": json.dumps(record, sort_keys=True, indent=2)+"\n"}
