"""An independent tick-by-tick census on the five-point calendar."""

from itertools import product


def calendar():
    for a, sent, begun, done, limit in product(range(5), repeat=5):
        if not a <= sent <= begun < done:
            continue
        counts = {"outside": 0, "queue": 0, "service": 0, "total": 0}
        for tick in range(4):
            if a <= tick < done:
                counts["total"] += 1
                if tick < sent:
                    counts["outside"] += 1
                elif tick < begun:
                    counts["queue"] += 1
                else:
                    counts["service"] += 1
        counts["late"] = counts["total"] > limit
        yield [a, counts["service"], limit], [sent, begun, done], counts


def check(measure):
    rows = list(calendar())
    count = 0
    for pair in product(rows, repeat=2):
        for owners in (("b", "b"), ("b", "A")):
            jobs, times, items = {}, {}, {}
            bins = {}
            for name, owner, (work, clock, item) in zip(("Z", "1"), owners, pair):
                jobs[name] = [owner, *work]
                times[name] = list(clock)
                items[name] = item
                bins.setdefault(owner, []).append(item)
            sides = {owner: {"total": sum(v["total"] for v in group),
                             "worst": max(v["total"] for v in group),
                             "late": len([v for v in group if v["late"]])}
                     for owner, group in bins.items()}
            latest = next(t for t in reversed(range(5)) if any(t == r[2] for r in times.values()))
            got = measure(jobs, times)
            if (got != {"by_job": items, "by_side": sides, "end": latest}
                    or list(got["by_job"]) != ["1", "Z"]
                    or list(got["by_side"]) != sorted(bins)
                    or any(type(v["late"]) is not bool for v in got["by_job"].values())
                    or any(type(v["late"]) is not int for v in got["by_side"].values())):
                raise ValueError(("different accounting", jobs, times, got))
            count += 1
    if (len(rows), count) != (175, 61250):
        raise ValueError("incomplete enumeration")
    return count


if __name__ == "__main__":
    from jobtime import measure
    print("job pairs checked", check(measure))
