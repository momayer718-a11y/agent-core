"""Post hoc check of saturation, holding rules and the three-trip budget fixed."""
from collections import Counter
from mechanics import PATHS, follower, walk, require
from verify_mechanics import motion


def diagnostic():
    results = {}
    for seed, sides, initial in [(208, "西东", [10, 8]), (213, "东西", [11, 8])]:
        totals = {}
        for path in PATHS:
            final = walk(initial, path)["states"][-1]
            nxt = follower(final, sides)
            check = motion(dict(zip(sides, final)))
            require(nxt["total"] == check["total"], "next cost")
            require((nxt["total"] == 12) == (min(final) == 4), "floor")
            totals[path] = nxt["total"]
        results[str(seed)] = dict(by_path=totals,
                                  histogram={str(k): n for k, n in Counter(totals.values()).items()})
    return results


if __name__ == "__main__":
    print(diagnostic())
