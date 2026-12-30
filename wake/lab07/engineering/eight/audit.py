"""Independent occupancy count on a short clock. No long clock expansion."""

from collections import Counter
from itertools import combinations_with_replacement, product
import json

from waitparts import cover


def runs(busy, shift):
    starts = [i + shift for i, value in enumerate(busy)
              if value and (i == 0 or not busy[i-1])]
    ends = [i + shift + 1 for i, value in enumerate(busy)
            if value and (i+1 == len(busy) or not busy[i+1])]
    return [[lo, hi] for lo, hi in zip(starts, ends, strict=True)]


def expected(t, size, floor, shift):
    some = [k > 0 for k in t]
    every = [size > 0 and k == size for k in t]
    shared = runs(every, shift)
    return dict(common=shared[0] if shared else None, shared=sum(every),
                union=runs(some, shift), total=sum(some), floor=floor)


def schedules(size):
    stats = Counter()
    intervals = tuple(combinations_with_replacement(range(6), 2))
    counts = {(a, b): tuple(int(a <= t < b) for t in range(5)) for a, b in intervals}
    for choice in product(intervals, repeat=size):
        t = [0]*5
        for point in choice:
            for i, v in enumerate(counts[point]):
                t[i] += v
        lengths = [b-a for a, b in choice]
        shortest = min(lengths, default=None)
        positive = [(a, b) for a, b in choice if b > a]
        low = expected(t, size, shortest, 0)
        for shift in (0, (1 << 63)-6):
            rows = [[a+shift, b+shift] for a, b in choice]
            value = cover(rows)
            if value != (low if shift == 0 else expected(t, size, shortest, shift)):
                raise AssertionError((choice, value, shift))
        stats["lists"] += 1
        stats["minimum_as_common_length"] += (shortest or 0) != low["shared"]
        stats["positive_minimum_no_common"] += bool(shortest and not low["shared"])
        stats["sum_as_total"] += sum(lengths) != low["total"]
        stats["ignore_empty_rows"] += 0 in lengths
        stats["lost_common_if_empty"] += int(0 in lengths and bool(positive)
                                              and max(t) == len(positive))
        # If a join at a tick has no interval crossing through that tick,
        # merging strict overlaps alone would split one run there.
        stats["missed_join"] += any(t[i-1] and t[i] and not any(a < i < b for a, b in positive)
                                    for i in range(1, 5))
    return dict(stats)


def audit():
    levels = [schedules(size) for size in range(5)]
    sums = Counter()
    for row in levels:
        sums.update(row)
    n = 100_000
    for spacing in (1, 2):
        rows = [[i*spacing, i*spacing + 1] for i in reversed(range(n))]
        out = cover(rows)
        want = [[0, n]] if spacing == 1 else rows[::-1]
        if out != dict(common=None, shared=0, union=want, total=n, floor=1):
            raise AssertionError("reverse schedule")
    return {"levels": levels, "all": dict(sums), "reverse": n}


def record():
    return json.dumps(audit(), indent=2, sort_keys=True) + "\n"


if __name__ == "__main__":
    print(record(), end="")
