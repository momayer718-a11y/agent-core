"""Direct event-delivery checks, independent of the projection in sightline."""

from collections import Counter, defaultdict
from itertools import product
import json

from sightline import frame


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def delivery(rows, at):
    events = defaultdict(list)
    open_rows = []
    for i, (a, w, s, d, k) in enumerate(rows):
        events[a].append(("arrive", i, w))
        events[s].append(("send", i, s - a))
        events[k].append(("receive", i, [d - a, k - a]))
    for t in range(at + 1):
        for r in open_rows:
            r[0] += 1
        for kind, i, value in events[t]:
            if kind == "arrive":
                open_rows.append([0, value, None, None, None])
            elif kind == "send":
                open_rows[i][2] = value
            else:
                open_rows[i][3:] = value
    return open_rows


def small():
    ticks = range(7)
    jobs = [(a, h, s, d, r) for a, h, s, d, r in product(ticks, repeat=5)
            if h <= s - a and s < d and r >= d]
    levels = [Counter() for _ in range(3)]
    summaries = [Counter() for _ in levels]
    origin = 2**63 - 7
    for at in ticks:
        old = [j for j in jobs if j[0] < at]
        for n in range(3):
            c = levels[n]
            for raw in product(old, repeat=n):
                if n == 2 and raw[0][0] >= raw[1][0]:
                    continue
                rows = list(map(list, raw))
                target = delivery(rows, at)
                seen = frame(rows, at)
                require(seen == target and raw == tuple(map(tuple, rows)), (raw, at))
                shifted = [[a + origin, h, s + origin, d + origin, r + origin] for a, h, s, d, r in raw]
                require(frame(shifted, at + origin) == target, "origin")
                summaries[n][at, tuple(map(tuple, seen))] += 1
                c["cases"] += 1
                c["unreceived_completion"] += any(d <= at < k for a, h, s, d, k in raw)
                c["same_tick_receipt"] += any(k == at for a, h, s, d, k in raw)
                c["same_tick_submission"] += any(s == at for a, h, s, d, k in raw)
                c["intent_only"] += any(at < s for a, h, s, d, k in raw)
                c["receipt_reordered"] += n == 2 and raw[0][4] > raw[1][4] and raw[1][4] <= at
                c["actual_wait_exceeds_intent"] += any(s <= at and s > a + h for a, h, s, d, k in raw)
    for c, histogram in zip(levels, summaries):
        c["visible_groups_at_tick"] = len(histogram)
        c["ambiguous_groups"] = sum(v > 1 for v in histogram.values())
        c["largest_group"] = max(histogram.values())
    return dict(rows=len(jobs), levels=levels, cases=sum(c["cases"] for c in levels))


def malformed():
    counts = Counter()
    for raw in product(range(5), repeat=5):
        a, h, s, d, k = raw
        for t in range(5):
            valid = a < t and h <= s-a and d > s and k >= d
            try:
                frame([list(raw)], t)
            except ValueError:
                require(not valid, (raw, t))
                counts["rejected"] += 1
                counts["hidden_malformed"] += a < t < s
            else:
                require(valid, (raw, t))
                counts["accepted"] += 1
    return counts


def long():
    n = 100_000
    rows = [[i, 1, 2*n-i, 2*n-i+1, 2*n-i+2] for i in range(n)]
    now = 2*n
    seen = frame(rows, now)
    require(len(seen) == n, "truncated list")
    for i, item in enumerate(seen):
        send = 2*n - 2*i
        values = [send+1, send+2] if i >= 2 else [None, None]
        require(item == [now-i, 1, send] + values, i)
    return dict(jobs=n, visible_submissions=n, visible_receipts=n-2)


def audit():
    return dict(small=small(), validation=malformed(), reverse_receipts=long())


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2, sort_keys=True))
