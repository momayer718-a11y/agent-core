"""Compare pooled and gap-specific memory, preserving repeated physical cases."""

from collections import Counter
import json

from contrast import pooled, interval
from field import check, development
from series import WORLDS, pretty, save, study


def third():
    files = {}
    checks = {}
    for label, build in (("pool", pooled), ("gap", interval)):
        files.update(study(label, development(), build, 108, remove_chip=True))
        for world in WORLDS:
            key = label + "_" + world
            counts = Counter()
            seen = {}
            exceptions = []
            for line in files[key + ".jsonl"].splitlines():
                row = json.loads(line)
                scene = tuple(row["scene"])
                n, a, b, c, s, j = scene
                row.pop("limit")
                if scene in seen:
                    check(row == seen[scene], "dependence on unused parameter")
                    counts["exact_repeats"] += 1
                    continue
                seen[scene] = row
                counts["physical"] += 1
                counts["joint"] += row["joint"]
                counts["hurt"] += row["hurt"]
                counts["unchanged"] += not any(row["actions"])
                counts["waits"] += sum(act.bit_count() for act in row["actions"])
                expected = [0, 0]
                if s >= 0:
                    k = max(2, j + 1)
                    expected[s] = (1 << n) - (1 << k) if world == "press" else 1 << k
                if (expected != row["actions"] or row["joint"] != int(s >= 0 and world == "press")
                        or row["hurt"] != int(s >= 0 and world == "meter")
                        or (world == "press" and row["first"]["harm"] is not None)):
                    exceptions.append(row)
            check(len(seen) == 27 and counts["exact_repeats"] == 81, "physical denominator")
            checks[key] = dict(counts=counts, exceptions=exceptions)
    files["replicates.json"] = pretty(checks)
    return files


if __name__ == "__main__":
    save(third())
