"""Follow-up and preregistered analytic check for both development sweeps."""

from collections import Counter
import json
from math import gcd
from pathlib import Path

from carry import carry
from field import development
from series import WORLDS, pretty, save, study


def predicted(label, scene, limit):
    n, a, b, c, side, j = scene
    if side < 0:
        return None
    r = (limit + c - 1) // c
    if label == "clear":
        if limit % c == 1 and j % r < r - 1:
            return (j // r + 1) * r - 1
        return None
    if gcd(c, limit) == 1:
        return next(i for i in range(j + 1, n) if (i * c + 1) % limit == 0)
    return None


def compare(files):
    audit = {}
    for label in ("clear", "carry"):
        for world in WORLDS:
            name = label + "_" + world
            file = name + ".jsonl"
            text = files[file] if label == "carry" else Path(file).read_text()
            totals = Counter()
            errors = []
            for line in text.splitlines():
                row = json.loads(line)
                n, a, b, c, side, j = row["scene"]
                limit = row["limit"]
                split = predicted(label, row["scene"], limit)
                joint = int(world == "press" and split is not None and split * c < limit)
                actual = row["first"]["split"]
                totals["cases"] += 1
                totals["predicted_split"] += split is not None
                totals["observed_split"] += actual is not None
                totals["predicted_joint"] += joint
                totals["observed_joint"] += row["joint"]
                totals["split_errors"] += actual != split
                totals["joint_errors"] += joint != row["joint"]
                broken = False
                if world == "press" and actual is not None:
                    totals["freeze_checks"] += 1
                    for act in row["actions"]:
                        if act >> actual not in (0, (1 << (n - actual)) - 1):
                            broken = True
                    totals["freeze_errors"] += broken
                if actual != split or joint != row["joint"] or broken:
                    errors.append(row)
            audit[name] = dict(counts=totals, errors=errors)
    return audit


def second():
    files = study("carry", development(), carry, 108, remove_chip=True)
    files["arithmetic.json"] = pretty(compare(files))
    return files


if __name__ == "__main__":
    save(second())
