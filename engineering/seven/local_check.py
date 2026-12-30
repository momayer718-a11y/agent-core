"""Try all 524288 labelled binary books and targets by direct equality tests."""

import argparse
import json
import sys
from collections import Counter
from itertools import combinations, product
from pathlib import Path

HERE = Path(__file__).resolve().parent
if (HERE.parents[1] / "corework/localscope.py").is_file():
    sys.path.insert(0, str(HERE.parents[1]))
from corework.localscope import _check

COLS = list("xyz")
POINTS = list(product((0, 1), repeat=3))
MASKS = [i for n in range(4) for i in combinations(range(3), n)]
# Which *individual* prior points agree with this point on just these positions?
TABLE = {
    x: {
        m: sum(1 << i for i, y in enumerate(POINTS) if all(x[j] == y[j] for j in m))
        for m in MASKS
    }
    for x in POINTS
}


def direct(rows, pos, neg, x):
    valid = []
    for m, seen in TABLE[x].items():
        if pos & seen and not neg & seen:
            if all(neg & TABLE[x][tuple(j for j in m if j != i)] for i in m):
                hits = [key for key, index in rows if (1 << index) & seen]
                valid.append(("".join(COLS[i] for i in m), hits))
    return valid


def count(full):
    totals = Counter()
    step = 1 if full else 31
    for packed in range(0, 65536, step):
        gain, other = divmod(packed, 256)
        examples = []
        labels = {}
        ix = {}
        for key, bits, flag in (("g", gain, True), ("o", other, False)):
            for i, v in enumerate(POINTS):
                if bits & (1 << i):
                    name = key + str(i)
                    examples.append({"id": name, "values": list(v)})
                    labels[name] = flag
                    ix[name] = i
        for j, target in enumerate(POINTS):
            result = _check(
                COLS, {"values": list(target), "missing": []}, examples, labels
            )
            totals["queries"] += 1
            if (gain & other) & (1 << j):
                assert result["clash"] == ["g" + str(j), "o" + str(j)]
                expected = "conflict"
                assert not result["gain"] and not result["other"]
            else:
                state = set()
                for label, own, opp in (("gain", gain, other), ("other", other, gain)):
                    rows = result[label]
                    actual = [("".join(r["columns"]), r["matches"]) for r in rows]
                    if gain and other:
                        answer = direct(ix.items(), own, opp, target)
                        for row in rows:
                            keys = row["columns"]
                            assert set(keys) == row["necessary"].keys()
                            for key, name in row["necessary"].items():
                                assert labels[name] != (label == "gain")
                                y = POINTS[ix[name]]
                                assert [
                                    n
                                    for n in keys
                                    if target[COLS.index(n)] != y[COLS.index(n)]
                                ] == [key]
                                totals["necessity"] += 1
                    else:
                        answer = (
                            [("xyz", [label[0] + str(j)])] if own & (1 << j) else []
                        )
                    assert actual == answer, (packed, j, label, actual, answer)
                    if answer:
                        state.add(label)
                expected = (
                    "unseen"
                    if not state
                    else "ambiguous"
                    if len(state) == 2
                    else "consistent"
                    if "gain" in state
                    else "opposed"
                )
            assert result["state"] == expected
            totals[expected] += 1
    if full:
        assert (
            totals["queries"] == 4**8 * 8 and totals["consistent"] == totals["opposed"]
        )
    return totals


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable checks")
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    p.add_argument("--full", action="store_true")
    a = p.parse_args()
    q = count(a.full)
    if a.check:
        if a.full:
            assert q == json.loads((HERE / "local_check.json").read_text())
        print("complete direct subset checks", q["queries"])
    else:
        print(json.dumps(q, indent=2, sort_keys=True))
