"""Synthetic work archive and scoring apparatus. No predictor imports."""

import csv
from io import StringIO
from itertools import product


DEVELOPMENT = ("0011", "0101", "1100")


def words(low, high):
    for length in range(low, high + 1):
        for item in product("xy", repeat=length):
            yield "".join(item)


def layouts():
    return [f"{n:04b}" for n in range(16)]


def run(layout, order, *, skip_equal=False, renamed=False):
    """Return imprint, source at the front, and whether source 0 never left."""
    line = list(range(4))
    uninterrupted = True
    for mark in order:
        if mark not in ("x", "y"):
            raise ValueError("unknown work mark")
        if (mark == "x") != renamed:
            line.append(line.pop(0))
        elif not skip_equal or layout[line[0]] != layout[line[1]]:
            line[0], line[1] = line[1], line[0]
        uninterrupted &= line[0] == 0
    return layout[line[0]], line[0], uninterrupted


def table(rows):
    text = StringIO()
    csv.writer(text, lineterminator="\n").writerows(rows)
    return text.getvalue()


def archive():
    return table([["layout", "word", "imprint"]] + [
        [layout, word, run(layout, word)[0]]
        for layout in DEVELOPMENT for word in words(0, 8)
    ])


if __name__ == "__main__":
    print(archive(), end="")
