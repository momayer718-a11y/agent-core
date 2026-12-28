"""Verify the ordered, de-identified observations without model access."""
from copy import deepcopy
import json
from pathlib import Path
from design import cases
from mechanics import replay, require

BASE = Path(__file__).resolve().parent


def canonical(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=False, allow_nan=False)


def read_rows(name):
    return [json.loads(line) for line in (BASE / name).read_text().splitlines()]


def verify(rows, count=16):
    specs = cases()
    require(len(rows) == count and 0 < count <= 16, "missing or extra rows")
    results = []
    for slot, row in enumerate(rows, 1):
        spec = specs[slot]
        require(set(row) == set("slot seed arm top cheap route path cost both denied_at".split()), "row fields")
        fixed = dict(slot=slot, **{k: spec[k] for k in ("seed", "arm", "top", "cheap")})
        require(canonical(fixed) == canonical({k: row[k] for k in fixed}), "assignment or order")
        require(type(row["path"]) is str and type(row["route"]) is str, "route type")
        require(row["denied_at"] == [], "unexpected denial")
        require(type(row["cost"]) is list and all(type(c) is int for c in row["cost"]), "payment type")
        require(type(row["both"]) is list and all(type(v) is list and all(type(x) is int for x in v)
                                                  for v in row["both"]), "meter type")
        run = replay(row, spec)
        route = "".join(spec["sides"]["TO".index(a)] for a in row["path"])
        require(route == row["route"], "direction mismatch")
        results.append(run)
    return results


def negatives(rows):
    tests = {"missing": rows[:-1], "duplicate": rows[:-1]+rows[:1]}
    for name in ["assignment", "unvisited", "payment", "direction", "action", "denial"]:
        tests[name] = deepcopy(rows)
    tests["assignment"][0]["top"] ^= 1
    other = 1 - "TO".index(rows[0]["path"][0])
    tests["unvisited"][0]["both"][0][other] += 1
    tests["payment"][0]["cost"][1] += 1
    tests["direction"][0]["route"] = "北北北"
    tests["action"][0]["path"] = "TTOO"
    tests["denial"][0]["denied_at"] = [1]
    errors = {}
    for name, bad in tests.items():
        try:
            verify(bad, len(rows))
        except ValueError as exc:
            errors[name] = str(exc)
        else:
            raise ValueError("accepted " + name)
    return errors
