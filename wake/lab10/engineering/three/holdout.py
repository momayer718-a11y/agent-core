"""Register the new order set and fit a flow relation on old work only."""

from itertools import combinations, permutations
import json
from pathlib import Path

from files import read, table
from plant import Plant


def words():
    orders = set()
    for major, other, rare in permutations("ABC"):
        for five in combinations(range(9), 5):
            rest = sorted(set(range(9)).difference(five))
            for single in rest:
                row = [other] * 9
                for pos in five:
                    row[pos] = major
                row[single] = rare
                orders.add("".join(row))
    if len(orders) != 3024:
        raise ValueError("order set")
    return iter(sorted(orders))


def replay(old):
    for row in read(old):
        unit = Plant(row["origin"])
        motion = ""
        for q, c, m in zip(row["word"], row["colors"], row["clears"], strict=True):
            actual, clear, pulse = unit.tick(q)
            if c != actual or int(m) != clear or clear & pulse:
                raise ValueError("old episode changed")
            motion += str(pulse)
        yield dict(**row, motion=motion)


def fit_flow(records):
    # Use the same two inputs as the clear relation, only change the response.
    states = ("00", "01", "10", "11")
    counts = {k: {v: {s: [0, 0] for s in states} for v in "ABC"} for k in ("loop", "bath")}
    for row in read(records):
        pending = set()
        for q, m, p in zip(row["word"], row["clears"], row["motion"], strict=True):
            for i, v in enumerate("ABC"):
                key = str(int(v in pending)) + str(int(q == v))
                event = bool((int(m) | int(p)) & (1 << i))
                counts[row["origin"]][v][key][int(event)] += 1
                if int(m) & (1 << i):
                    pending.discard(v)
                elif q == v:
                    pending.add(v)
    expected = {v: [s for s in states if all(c[v][s][0] == 0 and c[v][s][1] > 0
                                               for c in counts.values())]
                for v in "ABC"}
    return dict(counts=counts, expected=expected)


def training():
    records = table(replay(Path("old.csv").read_bytes()))
    flow = fit_flow(records)
    return {"old_motion.csv": records,
            "motion.json": (json.dumps(flow, indent=2, sort_keys=True) + "\n").encode("ascii")}


def model():
    base = json.loads(Path("frozen.json").read_bytes())
    base["flow"] = json.loads(Path("motion.json").read_bytes())["expected"]
    return json.dumps(base, sort_keys=True).encode("ascii")
