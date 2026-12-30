"""A zero-error upper bound from observationally identical waiting prefixes."""

from collections import defaultdict
from press import simulate, visible
from record import first_index, table
from rule import decide


def past(seq):
    return tuple(visible(seq[:i], event[0]) for i, event in enumerate(seq))


def limits(label, grid):
    buckets = defaultdict(list)
    for pair in grid():
        # Keep every setting fixed except the hidden duration of the trace.
        k = (pair.period, pair.radius, pair.drift, pair.lead, pair.load,
             pair.extra, pair.event, pair.lag)
        buckets[k].append(pair)
    output = []
    for family in buckets.values():
        runs = {}
        for pair in family:
            runs[pair.key] = tuple(past(simulate(pair, j, decide, "keep").a)
                                   for j in (0, 1))
        for pair in family:
            stay, away = runs[pair.key]
            def matches(n):
                return [x.key for x in family if runs[x.key][0][:n] == away[:n]]
            index = next((i for i in range(pair.event+2, len(away))
                          if not matches(i+1)), "")
            initial = first_index(x != y for x, y in zip(stay, away))
            early = matches(pair.event+3)
            last = matches(pair.event+4)
            output.append(dict(pair=pair.key, within=initial, certified=index,
                               same=int(pair.key in last), count_early=len(early),
                               count_deadline=len(last), witness=last[0] if last else "",
                               count_end=len(matches(len(away)))))
    output.sort(key=lambda row: row["pair"])
    return {label + "_bounds.csv": table(output)}
