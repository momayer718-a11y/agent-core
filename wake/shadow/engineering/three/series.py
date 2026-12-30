"""Fixed synthetic workloads and the two devices, kept outside the observer."""

import csv
import io
from itertools import permutations, product

STATIONS = "ABCD"
BASE = (4, 5, 10, 11)
SHAPES = (
    (0, 0, 0, 0),
    (2, 4, 6, 8),
    (0, 2, 4, 7),
    (0, 0, 7, 7),
    (2, 3, 0, 0),
    (0, 7, 0, 0),
)
ORDERS = tuple("".join(p) for p in permutations(STATIONS))
QUIET = "0000"


def profiles():
    for choices in product("012345", repeat=4):
        if choices.count("0") >= 2:
            yield "".join(choices)


def queue(order, turn):
    return order[turn:] + order[:turn]


def meters(profile, turn):
    return {q: BASE[i] + (1 if i < 2 else -1) * SHAPES[int(code)][turn]
            for i, (q, code) in enumerate(zip(STATIONS, profile, strict=True))}


def dispatch(readings, mechanism):
    if mechanism == "local":
        right = {q for q, value in readings.items() if value >= 8}
    elif mechanism == "rank":
        right = set(sorted(STATIONS, key=lambda q: (readings[q], q))[-2:])
    else:
        raise ValueError("unknown device")
    return {q: "R" if q in right else "L" for q in STATIONS}


def training():
    past = []
    for shift in (-1, 0, 1):
        readings = {q: BASE[i] + shift for i, q in enumerate(STATIONS)}
        labels = dispatch(readings, "local")
        if labels != dispatch(readings, "rank"):
            raise ValueError("different old tables")
        past.append({q: [readings[q], labels[q]] for q in STATIONS})
    return past


def csv_table(header, rows):
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(header.split())
    writer.writerows(rows)
    return buf.getvalue()
