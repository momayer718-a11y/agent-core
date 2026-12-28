"""Read-only reconstruction of anonymized visits. No private files needed."""
from copy import deepcopy
import json
from pathlib import Path
from design import layout, schedule
from physics import require, walk, optimum

BASE = Path(__file__).resolve().parent


def canonical(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False)


def read(name):
    return [json.loads(line) for line in (BASE / name).read_text().splitlines()]


def projection(seat, path, start):
    run = walk(start, path)
    sides = layout(seat["seed"])["sides"]
    return dict(**seat, route="".join(sides["TO".index(a)] for a in path),
                path=path, start=start, cost=run["cost"], both=run["states"][1:],
                commands=4, denied=[])


def verify(rows, count=24):
    require(len(rows) == count and 0 < count <= 24, "missing or extra visits")
    seats = schedule()
    results = []
    for i, row in enumerate(rows, 1):
        require(type(row) is dict and row.get("slot") == i, "duplicate or out of order")
        seat = seats[i]
        source = seat["source"]
        start = layout(seat["seed"])["initial"] if not source else results[source-1]["end"]
        p = row.get("path")
        require(isinstance(p, str), "path format")
        expected = projection(seat, p, start)
        for k, value in expected.items():
            require(canonical(row.get(k)) == canonical(value), f"visit {i} {k}")
        require(set(row) == set(expected), "unexpected or omitted field")
        normal = walk(start, p)
        frozen = walk(start, p, frozen=True)
        results.append(dict(slot=i, first=p[0], both_tried=len(set(p)) == 2,
                            total=normal["total"], end=normal["states"][-1],
                            frozen=frozen, saved_vs_frozen=frozen["total"]-normal["total"],
                            loss=normal["total"]-optimum(start)))
    return results


def reject_cases(rows):
    bad = {"missing": rows[:-1], "duplicate": rows[:-1] + rows[:1]}
    for key in ["price", "unseen", "source", "state", "identity", "length", "arm", "commands"]:
        bad[key] = deepcopy(rows)
    bad["price"][0]["cost"][0] += 1
    bad["unseen"][0]["both"][0][1 - "TO".index(rows[0]["path"][0])] += 1
    bad["source"][12]["source"] = rows[13]["source"]
    bad["state"][12]["start"][1] += 1
    bad["identity"][1]["route"] = "北北北"
    bad["length"][0]["path"] += "T"
    bad["arm"][0]["arm"] = "N"
    bad["commands"][0]["commands"] += 1
    refused = {}
    for label, altered in bad.items():
        try:
            verify(altered)
        except ValueError as error:
            refused[label] = str(error)
        else:
            raise ValueError("accepted corruption " + label)
    return refused
