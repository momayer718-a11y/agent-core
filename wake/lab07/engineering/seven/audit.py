"""Direct delivery oracle for the two clocks and malformed numeric rows."""

from collections import Counter
from itertools import product
import json

from localcue import project


def require(ok, why):
    if not ok:
        raise AssertionError(why)


def delivery(cells, at, before):
    local = set()
    found = {}
    for tick in range(5):
        for j, cell in enumerate(cells):
            if cell is None:
                continue
            value, known, seen = cell
            if tick == known and tick <= at:
                local.add(j)
            if tick == seen and tick < before:
                found[j] = value
    missing, late, values = [], [], []
    for j in range(len(cells)):
        values.append(None)
        if j not in found:
            missing.append(j)
        elif j not in local:
            late.append(j)
        else:
            values[-1] = found[j]
    return dict(values=values, missing=missing, late=late)


def exhaustive():
    ticks = range(5)
    options = [None] + [(v, k, s) for v, k, s in product(range(3), ticks, ticks) if s >= k]
    shift = 2**63 - 5
    counts = []
    for width in range(3):
        tally = Counter()
        for raw in product(options, repeat=width):
            cells = [list(c) if c else None for c in raw]
            moved = [[c[0], c[1]+shift, c[2]+shift] if c else None for c in raw]
            for at, before in product(ticks, repeat=2):
                result = delivery(cells, at, before)
                require(result == project(cells, at, before), (raw, at, before))
                require(result == project(moved, at+shift, before+shift), "shifted")
                hidden = [None if j in result["missing"] else row for j, row in enumerate(cells)]
                require(result == project(hidden, at, before), "hidden data leaked")
                tally["lists"] += 1
                tally["both_gaps"] += bool(result["missing"] and result["late"])
                tally["audit_inclusive_error"] += result != delivery(cells, at, before+1)
                tally["decision_exclusive_error"] += result != delivery(cells, at-1, before)
                tally["checking_local_first_error"] += any(
                    cells[j] and cells[j][1] > at for j in result["missing"])
                for key in ("missing", "late"):
                    tally[key+"_columns"] += len(result[key])
                tally["visible_columns"] += sum(v is not None for v in result["values"])
            require(tuple(tuple(c) if c else None for c in cells) == raw, "mutation")
        counts.append(tally)
    return dict(levels=counts, all=sum(counts, Counter()))


def invalid():
    c = Counter()
    for v, known, seen, at, before in product(range(-1, 5), repeat=5):
        valid = min(v, known, seen, at, before) >= 0 and seen >= known
        try:
            project([None, [v, known, seen]], at, before)
        except ValueError:
            require(not valid, "false rejection")
            c["rejected"] += 1
            c["invalid_behind_cutoff"] += min(at, before) >= 0 and seen >= before
        else:
            require(valid, "false acceptance")
            c["valid"] += 1
    return c


def wide():
    n = 100_000
    cells = [None if i % 5 == 0 else [i, n-i, 2*n-i] for i in range(n)]
    result = project(cells, n//3, 3*n//2)
    missing = [i for i in range(n) if not i % 5 or 2*i <= n]
    late = [i for i in range(n) if i % 5 and 2*i > n and 3*i < 2*n]
    values = [i if i % 5 and 3*i >= 2*n else None for i in range(n)]
    require(result == dict(missing=missing, late=late, values=values), "wide table")
    return dict(columns=n, missing=len(missing), late=len(late), visible=n-len(missing)-len(late))


def audit():
    return dict(legal=exhaustive(), numeric=invalid(), reverse=wide())


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True, indent=2))
