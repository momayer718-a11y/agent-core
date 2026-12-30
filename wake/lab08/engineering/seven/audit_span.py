"""Independent interval detector and bounded exhaustive comparison."""

import csv
from io import StringIO
from itertools import product
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from habitspan import spans


LIMIT = 2**63 - 1
STATE = {"N": "normal", "U": "unknown", "X": "changed", "|": "edge"}


def generate(word, high):
    def make(j, ch):
        base = LIMIT if high else 0
        actual = {"N": base, "U": None, "X": 0 if high else LIMIT}[ch]
        return {"id": f"x{j}", "base": base, "actual": actual}
    return [make(i, s) for i, s in enumerate(word)]


def reference(word, names):
    wrapped = "|" + word + "|"
    result = {"normal": [], "unknown": [], "runs": []}
    for name, ch in zip(names, word, strict=True):
        if ch != "X":
            result[STATE[ch]].append(name)
    for match in re.finditer("X+", word):
        lo, hi = match.span()
        flags = wrapped[lo:hi + 2]
        result["runs"].append(dict(ids=names[lo:hi], before=STATE[flags[0]],
                                   after=STATE[flags[-1]], single=flags == "NXN"))
    return result


def compare(word):
    low = generate(word, False)
    labels = [row["id"] for row in low]
    expected = reference(word, labels)
    flip = list(reversed(low))
    if (spans(low) != expected or spans(generate(word, True)) != expected or
            spans(flip) != reference(word[::-1], labels[::-1])):
        raise ArithmeticError(("span disagreement", word[:32]))
    return len(expected["runs"]), sum(r["single"] for r in expected["runs"])


def census():
    buf = StringIO(newline="")
    out = csv.writer(buf, lineterminator="\n")
    out.writerow(["size", "words", "comparisons", "runs", "singles"])
    for n in range(11):
        words = runs = singles = 0
        for chars in product("XNU", repeat=n):
            m, k = compare("".join(chars))
            words += 1
            runs += m
            singles += k
        out.writerow([n, words, 3 * words, runs, singles])
    for word in ("X" * 24000, "NU" * 12000, "NXNUXX" * 4000):
        m, k = compare(word)
        out.writerow([len(word), 1, 3, m, k])
    return buf.getvalue()


def sample(backwards):
    cases = ["", "NXN", "UXNUX", "XNXU", "NXXN", "XXX"]
    if backwards:
        cases.reverse()
    for word in cases:
        compare(word)
    bad = [True, (), [{}], [dict(id="Y", base=-1, actual=None)],
           [dict(id="Y", base=0, actual=False)], [dict(id="_", base=0, actual=0)]]
    for rows in reversed(bad) if backwards else bad:
        try:
            spans(rows)
        except ValueError:
            continue
        raise ArithmeticError("missed invalid row")
    return f"{int(backwards)},{len(cases)},{len(bad)}"


def fresh():
    rows = ["reverse,valid,invalid"]
    for mode in ("front", "back"):
        cmd = [sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()), mode]
        value = subprocess.check_output(cmd, text=True).strip()
        if value != f"{int(mode == 'back')},6,6":
            raise ArithmeticError("new process")
        rows.append(value)
    return "\n".join(rows) + "\n"


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(census() + fresh(), end="")
    elif sys.argv[1:] in (["front"], ["back"]):
        print(sample(sys.argv[1] == "back"))
    else:
        raise ValueError("unexpected input")
