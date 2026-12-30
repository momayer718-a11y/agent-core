"""Reference by sorting, rolling ordered list and inter-process round trips."""

from bisect import insort
import csv
from io import StringIO
from itertools import accumulate, product
import json
from pathlib import Path
import subprocess
import sys

from earlygaps import gaps


TOP = 2 ** 63 - 1
SIZES = (*range(1, 9), TOP)


def table(columns, items):
    f = StringIO(newline="")
    out = csv.writer(f, lineterminator="\n")
    out.writerow(columns.split())
    out.writerows(items)
    return f.getvalue()


def expected(stamps, size):
    distances = [y - x for x, y in zip(stamps, stamps[1:])]
    records = []
    for j in range(len(stamps)):
        d = distances[j - 1] if j else None
        past = sorted(distances[max(0, j - 1 - size):j - 1]) if j > 1 else []
        n = len(past)
        middle = None if not n else sum((past[(n - 1) // 2], past[n // 2]))
        records.append({"gap": d, "median2": middle,
                        "early": None if n == 0 else d + d < middle})
    return records


def census():
    rows = []
    for size in SIZES:
        if gaps([], size) != []:
            raise ArithmeticError("empty list")
    rows.append(["empty", 9, 0, 0, 0, 0])
    for n in range(8):
        examined = undecided = earlier = equal = later = 0
        for ds in product(range(1, 5), repeat=n):
            base = list(accumulate(ds, initial=0))
            high = [TOP - base[-1] + t for t in base]
            for size in SIZES:
                want = expected(base, size)
                for seq in (base, high):
                    if gaps(seq, size) != want:
                        raise ArithmeticError(("median disagreement", ds, size))
                    examined += 1
                for r in want:
                    if r["early"] is None:
                        undecided += 2
                    elif r["early"]:
                        earlier += 2
                    elif 2 * r["gap"] == r["median2"]:
                        equal += 2
                    else:
                        later += 2
        if examined != 18 * 4 ** n or undecided + earlier + equal + later != examined * (n + 1):
            raise ArithmeticError("enumeration")
        rows.append([n, examined, undecided, earlier, equal, later])
    return table("intervals cases unknown early equal late", rows)


def long_streams():
    results = []
    patterns = {"rising": list(range(1, 6001)),
                "falling": list(range(6000, 0, -1)),
                "repeats": [((j * 37) ^ (j // 19) ^ (j * j)) % 101 + 1 for j in range(6000)],
                "jumps": [1 if j % 3 == 0 else 2 ** 43 + j % 13 for j in range(6000)]}
    for label, ds in patterns.items():
        stamps = list(accumulate(ds, initial=TOP - sum(ds)))
        for size in (1, 2, 7, 32, 157, 510, 2049, TOP):
            output = gaps(stamps, size)
            window = []
            yes = 0
            if output[0] != {"gap": None, "median2": None, "early": None}:
                raise ArithmeticError("first row")
            for pos, (v, r) in enumerate(zip(ds, output[1:], strict=True)):
                count = len(window)
                m = window[(count - 1) // 2] + window[count // 2] if count else None
                flag = v * 2 < m if count else None
                if r["gap"] != v or r["median2"] != m or r["early"] is not flag:
                    raise ArithmeticError(("sliding window", label, size, pos))
                yes += flag is True
                if pos >= size:
                    window.remove(ds[pos - size])
                insort(window, v)
            results.append([label, size, len(output), yes])
    return table("stream window rows early", results)


CHILD = """
import sys, json
sys.path.insert(0, sys.argv[1])
from earlygaps import gaps
rows = []
for a,w in json.load(sys.stdin):
    try:
        rows.append(gaps(a,w))
    except ValueError:
        rows.append("rejected")
print(json.dumps(rows))
"""


def readers():
    good = [([], 1), ([TOP], TOP), ([0, 3, 7, 10, 15], 2), ([0, TOP - 1, TOP], 3)]
    bad = [([], 0), ([], False), ([0, True], 4), ([1, 1], 1), ([0, TOP + 1], 2),
           ([0, 3, 2], 2), ({"t": 1}, 3), ([1.0], 4)]
    batch = good + bad
    desired = [expected(a, w) for a, w in good] + ["rejected"] * len(bad)
    rows = []
    for direction in (1, -1):
        p = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", CHILD,
                            str(Path(__file__).resolve().parent)],
                           input=json.dumps(batch[::direction]), text=True,
                           capture_output=True, check=True)
        if p.stderr or json.loads(p.stdout) != desired[::direction]:
            raise ArithmeticError("new reader")
        rows.append([direction, len(good), len(bad)])
    return table("order valid rejected", rows)


if __name__ == "__main__":
    print(census(), end="")
    print(long_streams(), end="")
    print(readers(), end="")
