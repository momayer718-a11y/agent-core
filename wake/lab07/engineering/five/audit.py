"""Occupancy audit by explicit service sets and large closed-form cases."""

from collections import Counter
from itertools import product
import json

from slots import occupancy


def check(ok, label):
    if not ok:
        raise AssertionError(label)


def small(n):
    names = ("z", "A", "q.2", "0")[:n]
    choices = [(s, a, b) for s, a, b in product(range(4), repeat=3) if s <= a < b]
    check(len(choices) == 10, "timing row count")
    counts = Counter()
    for instance in product(choices, repeat=n):
        times = {k: list(row) for k, row in zip(names, instance)}
        frozen = {k: row.copy() for k, row in times.items()}
        live = [sorted(k for k, (_, a, b) in times.items() if a <= tick < b) for tick in range(3)]
        loads = list(map(len, live))
        closed_peak = max(sum(a <= t <= b for _, a, b in instance) for t in range(4))
        submitted_peak = max(sum(s <= t < b for s, _, b in instance) for t in range(3))
        peak = max(loads)
        for cap in range(1, 5):
            blocked = [t for t, x in enumerate(loads) if x > cap]
            t = blocked[0] if blocked else None
            expected = dict(peak=peak, busy=sum(bool(r) for r in live), area=sum(loads),
                            over=len(blocked), first=t, witness=live[t] if blocked else [])
            check(occupancy(times, cap) == expected, (n, instance, cap))
            check(occupancy(dict(reversed(times.items())), cap) == expected, "input order")
            check(times == frozen, "mutation")
            counts["cases"] += 1
            counts["overloaded"] += bool(blocked)
            counts["first_at_zero"] += t == 0
            counts["peak_later_than_first"] += bool(blocked) and len(live[t]) < peak
            counts["closed_endpoint_false_alarm"] += peak <= cap < closed_peak
            counts["counting_queue_false_alarm"] += peak <= cap < submitted_peak
            counts["excess_area_differs_from_time"] += sum(max(0, x - cap) for x in loads) != len(blocked)
    check(counts["cases"] == 4 * 10**n, "denominator")
    return counts


def large():
    limit, size = 2**63 - 1, 100_000
    jobs = [f"j{i:06}" for i in range(size)]
    # At the shared cut, half the machines release before replacements start.
    rows = {k: [0, i, limit - size] if i < size // 2 else [0, limit - size, limit]
            for i, k in enumerate(jobs)}
    half = size // 2
    expected = dict(peak=half, busy=limit, area=half * limit - half * (half - 1) // 2,
                    over=0, first=None, witness=[])
    check(occupancy(rows, half) == expected, "release in bulk")
    expected.update(over=limit - half + 1, first=half - 1, witness=jobs[:half])
    check(occupancy(rows, half - 1) == expected, "full first witness")
    short = {k: [i, 2 * i, 2 * i + 1] for i, k in enumerate(jobs)}
    check(occupancy(short, 1) == dict(peak=1, busy=size, area=size, over=0, first=None, witness=[]),
          "separated intervals")
    return dict(jobs=size, busy=limit, area=expected["area"], first=half - 1, size_of_witness=half)


def measure():
    levels = [small(i) for i in range(5)]
    return dict(levels=levels, totals=sum(levels, Counter()), large=large())


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2, sort_keys=True))
