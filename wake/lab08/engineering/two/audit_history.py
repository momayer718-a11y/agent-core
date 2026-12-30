"""Independent suffix oracle, finite enumeration and a read-only restart."""

import csv
import io
import json
from pathlib import Path
import subprocess
import sys

from renewal import anchor


A, B = "a" * 64, "b" * 64
SYMBOLS = (("verified", A), ("verified", B)) + tuple(
    (s, d) for s in ("unknown", "conflict") for d in (None, A, B)
)


def suffix(rows):
    """On valid inputs, extend backwards until encountering a hard boundary."""
    if not rows or rows[-1]["state"] != "verified":
        return None
    end = rows[-1]
    index = end["seq"]
    for row in reversed(rows):
        if row["epoch"] != end["epoch"] or row["state"] == "conflict":
            break
        if row["state"] == "verified":
            if row["evidence"] != end["evidence"]:
                break
            index = row["seq"]
    return index


def enumerate_histories():
    # Each node is a distinct input. Use nonconsecutive seq and epoch values.
    counts = [[0, 0, 0] for _ in range(6)]
    seqs = (3, 6, 10, 21, 34)
    rows = []

    def visit(epoch):
        n = len(rows)
        expected = suffix(rows)
        actual = anchor(rows)
        if type(actual) is not type(expected) or actual != expected:
            raise ArithmeticError(f"suffix disagreement at length {n}")
        kind = 0 if actual is None else 1 if actual == seqs[n - 1] else 2
        counts[n][kind] += 1
        if n < len(seqs):
            for e in ((epoch, epoch + 3) if n else (epoch,)):
                for state, digest in SYMBOLS:
                    rows.append(dict(seq=seqs[n], epoch=e, state=state, evidence=digest))
                    visit(e)
                    rows.pop()

    visit(4)
    result = [["length", "cases", "none", "latest", "earlier"]]
    for n, fields in enumerate(counts):
        total = 8**n * 2**max(n - 1, 0)
        if sum(fields) != total:
            raise ArithmeticError("incomplete enumeration")
        result.append([n, total, *fields])
    return result


READER = """
import json, os, sys
sys.path.insert(0, sys.argv[1])
from renewal import anchor
records = json.load(sys.stdin)
print(json.dumps([anchor(r) for r in records]), flush=True)
os._exit(int(sys.argv[2]))
"""


def read_once(inputs, status):
    child = subprocess.run(
        [sys.executable, "-I", "-S", "-B", "-c", READER,
         str(Path(__file__).resolve().parent), str(status)],
        input=json.dumps(inputs), text=True, capture_output=True,
    )
    if child.returncode != status or child.stderr:
        raise RuntimeError("reader exited unexpectedly")
    return json.loads(child.stdout)


def restart():
    def row(n, state="verified", digest=A, epoch=2):
        return dict(seq=n, epoch=epoch, state=state, evidence=digest)

    gap = [row(4), row(7, "unknown", None)]
    scenarios = {
        "same": (gap, [row(11)], 4),
        "gap_only": (gap, [row(11, "unknown", A)], None),
        "conflicted": (gap + [row(8, "conflict")], [row(11)], 11),
        "renewed": (gap + [row(8, "unknown", None, 3)], [row(11, epoch=3)], 11),
        "different": (gap, [row(11, digest=B)], 11),
        "reverted": (gap + [row(8, digest=B), row(9, "unknown", None)], [row(11)], 11),
    }
    # The first reader reports the gap then exits abnormally. No interpreter
    # state, candidate start or first answer is passed to the next reader.
    before = [p for p, _, _ in scenarios.values()]
    after = [p + more for p, more, _ in scenarios.values()]
    expected = [v for _, _, v in scenarios.values()]
    first = read_once(before, 31)
    restored = read_once(after, 0)
    again = read_once(after, 0)
    if first != [None] * len(before) or restored != expected or again != expected:
        raise ArithmeticError("unexpected result following exit or reread")
    table = [["case", "before_exit", "fresh_reader", "second_fresh_reader"]]
    for line in zip(scenarios, first, restored, again, strict=True):
        table.append(["none" if v is None else v for v in line])
    return table


def render(rows):
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue()


if __name__ == "__main__":
    print(render(enumerate_histories()), end="")
    print(render(restart()), end="")
