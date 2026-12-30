"""A finite calendar oracle that never computes the last-tick difference."""

from itertools import product


def check(overdue):
    cases = 0
    for cutoff in range(7):
        times = [None] + [[t for t in range(cutoff) if mask >> t & 1]
                          for mask in range(1 << cutoff)]
        for a, b in product(range(1, 4), repeat=2):
            limits = {"z": b, "0": a}
            for ha, hb in product(times, repeat=2):
                live = {k: v for k, v in (("z", hb), ("0", ha)) if v is not None}
                expected = {"late": [], "unknown": []}
                for name in ("0", "z"):
                    observed = set(live.get(name, []))
                    valid = set(range(max(0, cutoff - limits[name]), cutoff))
                    if not observed:
                        expected["unknown"].append(name)
                    elif observed.isdisjoint(valid):
                        expected["late"].append(name)
                actual = overdue(limits, live, cutoff)
                if actual != expected:
                    raise ValueError((limits, live, cutoff, expected, actual))
                cases += 1
    if cases != 51498:
        raise ValueError("incomplete oracle")
    print("independent cadence comparisons", cases, flush=True)


if __name__ == "__main__":
    from cadence import overdue

    check(overdue)
