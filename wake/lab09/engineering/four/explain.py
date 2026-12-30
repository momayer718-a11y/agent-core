"""After-the-fact explanation of the first newly caught error per group.

Enumerate all 81 clock vectors. At each hypothesized occurrence independently
try every completion of missing input bits. This diagnostic never picks a line.
"""

from collections import Counter
from csv import DictReader
from itertools import product
import json

OFFSETS = ((0, 0, 0, 0), (-1, 1, 0, -1), (1, -1, 0, -1))
LABELS = ("A", "B", "AND", "OR", "M")
SYMBOL = "0123456789ABCDEFGHIJKLMNOPQRSTUV"


def read(name):
    with open(name+".csv", encoding="ascii", newline="") as records:
        return list(DictReader(records))


def aligned(records, vector):
    data = {}
    for col, tag, bit, arrived in records:
        t = tag-100-vector[col]
        if not arrived-3 <= t <= arrived:
            return None
        data.setdefault(t, {})[col] = bit
    return data


def allowed(data):
    possible = set(LABELS)
    for items in data.values():
        if 3 not in items:
            continue
        at_t = set()
        for a, b, m in product(*[(items[i],) if i in items else (0, 1) for i in range(3)]):
            for name, truth in zip(LABELS, (a, b, min(a, b), max(a, b), m), strict=True):
                if items[3] == truth:
                    at_t.add(name)
        possible.intersection_update(at_t)
    return possible


def histogram(rows, cut, code):
    current = [r for r in rows if r[-1] < cut]
    counts = {shift: Counter() for shift in (-1, 0, 1)}
    vectors = {}
    for vector in product((-1, 0, 1), repeat=4):
        data = aligned(current, vector)
        if data is not None:
            gates = allowed(data)
            counts[vector[3]].update(gates)
            for gate in sorted(gates):
                vectors.setdefault(gate, vector)
    assert sum(2**i for i, g in enumerate(LABELS) if g in vectors) == SYMBOL.index(code)
    return dict(vectors=vectors, counts_by_Y=counts, cut=cut, candidates=code)


def outputs():
    examples = {}
    for r in read("pulse_minima"):
        key = r["stage"]+"_"+r["machine"]
        if key in examples or not int(r["gained"]):
            continue
        world, off = int(r["world"]), int(r["offset"])
        w = read(key+"_work")[world]
        c = int(r["full"])
        marks = read("pulse_"+key)
        info = dict(world=world, offset=off, gate=w["gate"], U=int(w["U"]),
                    C0=int(r["base"]), C15=c, gains=int(r["gained"]))
        ex = {}
        for mask in (0, 8, 15):
            data = []
            for col, name in enumerate("ABMY"):
                for t, bit in enumerate("0"+w[name]):
                    received = t+1
                    if t == 1 and (1 << col) & mask:
                        received = 4
                    if received < c:
                        data.append((col, 100+t+OFFSETS[off][col], int(bit), received))
            row = marks[48*world+16*off+mask]
            ex[mask] = dict(
                observations=sorted(data, key=lambda x: x[3]),
                at_choice=histogram(data, c, row["local"][c-1]),
                previous=histogram(data, c-1, row["local"][c-2]))
        examples[key] = dict(case=info, comparisons=ex)
    return {"witnesses.json": json.dumps(examples, sort_keys=True, indent=2)+"\n"}
