"""Post-run scoring. No thresholds or first errors are sent to the observer."""

from collections import Counter, defaultdict
from math import lcm

from files import read, table

METRICS = ("runs requests unanswered pending correct wrong holds saved cost kept left "
           "error_runs clean clean_holds clean_touched early earlier site after lead_sum "
           "cycle_first route_first cycle_saved route_saved").split()


def observations(files, stage, added):
    streams = [read(files[f"{stage}_{name}.csv"]) for name in
               (("pre", "at", "seen", "added") if added else ("pre", "at", "seen"))]
    for i, parts in enumerate(zip(*streams, strict=True)):
        if any(row["case"] != str(i) for row in parts):
            raise ValueError("case order")
        yield {k: v for row in parts for k, v in row.items()}


def evaluate(files, stage, added=()):
    modes = ("open", "wall", "learn_loop", "learn_bath", "capacity", "site", "after", "all", *added)
    counters = defaultdict(Counter)
    firsts = []
    scale = None
    for row in observations(files, stage, added):
        word = row["requests"]
        n = len(word)
        if scale is None:
            scale = lcm(*range(1, n+1))
        prior = row["old"]
        values = row["visible"]
        unknown = prior.count("?")
        pending = sum(x != "?" and y == "?" for x, y in zip(prior, values, strict=True))
        if unknown or pending:
            raise ValueError("incomplete feedback requires separate unresolved scoring")
        failed = sum((x != y) << j for j, (x, y) in enumerate(zip(prior, values, strict=True)))
        wrong = failed.bit_count()
        pos = (failed & -failed).bit_length() - 1
        firsts.append(dict(case=row["case"], first=pos+1 if wrong else "-", wrong=wrong,
                           unanswered=unknown, pending=pending))
        by_source = tuple(sum(1 << j for j, q in enumerate(word) if q == letter) for letter in "ABC")
        risk = 1 << "ABC".index(word[pos]) if wrong else 0
        opportunities = [(b, scale // b.bit_count(), (failed & b).bit_count())
                         for b in by_source if b]
        bits = [1 << "ABC".index(c) for c in word]
        for method in modes:
            masks = ("0" * n if method == "open" else "7" * n if method == "all" else row[method])
            if method == "site":
                held = int(masks[::-1], 2)
            else:
                held = sum(int(bool(int(m) & b)) << i
                           for i, (m, b) in enumerate(zip(masks, bits, strict=True)))
            k = held.bit_count()
            saved = (held & failed).bit_count()
            count = counters[row["kind"], row["change"], method]
            count.update(runs=1, requests=n, correct=n-wrong, wrong=wrong, unanswered=unknown,
                         pending=pending, holds=k, saved=saved, cost=k-saved,
                         kept=n-wrong-k+saved, left=wrong-saved, error_runs=int(bool(wrong)),
                         clean=int(not wrong), clean_holds=k if not wrong else 0,
                         clean_touched=int(not wrong and k > 0))
            # Counts multiplied by one common denominator. Each run keeps k stops.
            count["cycle_saved"] += k * wrong * (scale // n)
            for group, factor, errors in opportunities:
                count["route_saved"] += (held & group).bit_count() * factor * errors
            if not wrong:
                continue
            first_group = by_source["ABC".index(word[pos])]
            count["cycle_first"] += k * (scale // n)
            count["route_first"] += (first_group & held).bit_count() * (scale // first_group.bit_count())
            if method == "after":
                count["after"] += 1
            elif held & (1 << pos):
                if method == "site":
                    count["site"] += 1
                else:
                    start = pos
                    while start and int(masks[start-1]) & risk:
                        start -= 1
                    count["early"] += 1
                    count["earlier"] += int(start < pos)
                    count["lead_sum"] += pos - start
                    count["lead" + str(pos - start)] += 1
    records = []
    for (kind, change, method), counter in sorted(counters.items()):
        fields = METRICS + ["lead" + str(i) for i in range(n)]
        records.append(dict(kind=kind, change=change, method=method, scale=scale,
                            **{field: counter[field] for field in fields}))
    return {f"{stage}_first.csv": table(firsts), f"{stage}_scores.csv": table(records)}
