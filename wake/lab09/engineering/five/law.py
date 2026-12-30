"""Check a prediction made from the development counterexamples.

Only the equality of arrival times and a fixed tie order are used here.
This is a mechanism check by the scorer. It is never input to the policy.
"""

from collections import Counter
from csv import DictReader, writer
from io import StringIO


def read(prefix):
    with open(prefix+".csv", encoding="ascii", newline="") as f:
        return list(DictReader(f))


def outputs():
    data = StringIO()
    rows = writer(data, lineterminator="\n")
    fields = "runs turned joint clean harmed shifted first_gain_same first_gain_later".split()
    rows.writerow(["stage", "class", *fields])
    for stage in ("dev", "test"):
        cases = read(stage+"_arrivals")
        latch = read(stage+"_latch")
        instant = read(stage+"_instant")
        groups = {}
        for job, primary, no_fee in zip(cases, latch, instant, strict=True):
            word = "".join("S" if x == y else "D" for x, y in zip(job["A"], job["B"], strict=True))
            found = "D" in word and "S" in word[word.find("D"):]
            i = word.find("S", word.find("D")) if found else -1
            turn = i+1 if 0 <= i < 7 else -1
            joint = turn >= 0 and "S" in word[turn:]
            clean = joint and word[turn] == "S"
            mover = 2-int(job["priority"][i]) if turn >= 0 else 0
            for row in (primary, no_fee):
                assert int(row["turn"]) == turn and int(row["who"]) == mover
                assert int(row["joint"]) == joint
                assert int(row["split"]) == turn
                assert int(row["clean"]) == (joint if row is no_fee else clean)
            shifted = primary["shift6"]
            acts = [int(x, 36)//10 for x in shifted]
            mods = [idx for idx, a in enumerate(acts) if a]
            assert mods == ([] if turn < 0 else [2*i+mover-1])
            for side in (0, 1):
                diffs = [int(x, 36) % 10-int(y, 36) for x, y in
                         zip(shifted[side::2], primary["direct"][side::2], strict=True)]
                assert max(diffs) <= 0 and (sum(diffs) < 0) == (turn >= 0)
            category = ("never_split" if not found else "too_late" if turn < 0
                        else "no_repeat" if not joint else "immediate" if clean else "later")
            counts = groups.setdefault(category, Counter())
            counts.update(runs=1, turned=turn >= 0, joint=joint, clean=clean,
                          harmed=turn >= 0 and not joint, shifted=turn >= 0, first_gain_same=clean,
                          first_gain_later=joint and not clean)
        for label in ("never_split", "too_late", "no_repeat", "immediate", "later"):
            rows.writerow([stage, label, *(groups.get(label, Counter())[k] for k in fields)])
    return {"law.csv": data.getvalue()}
