"""Re-derive comparisons from FIFO order and single-wave geometry, independently."""

from collections import Counter
from itertools import product

import rebuild as ref

T = ref.T


def observation(own, position):
    # Use signed event offsets from now, not the per-row durations of the first grouping.
    here = own[position][0]
    events = []
    for start, wait, submit, final, learned in own[:position]:
        T.assertLess(submit, here)
        events.append((start-here, wait, submit-here,
                       (final-here, learned-here) if learned <= here else ()))
    return tuple(events)


def verify(samples, data, result):
    lookup = {tuple(r["work"]["case"]): r for r in data}
    all_rows = []
    for sample in samples:
        word = "000000"+sample["advances"]+"0"
        for combo in product(("stay", "move", "buffer"), ("shared", "separate", "batch"),
                             (0, 1), ("B", "A")):
            all_rows.append(lookup[(*combo, 12, 2, word)])
    by_calm = [Counter(), Counter()]
    keys = {"window": {}, "keep": {}}
    safe, chosen = set(), set()
    for i, row in enumerate(all_rows):
        work = row["work"]
        w, channel, gated, priority, period, retry, phase = work["case"]
        hold, direct = work["arms"]["keep"], work["arms"]["stop"]
        actual = row["extra"]["window"]
        by_calm[0].update(ref.count_values(work["calm"], actual))
        if ref.count_values(hold, actual)["both"]:
            by_calm[1].update(ref.count_values(work["calm"], actual))

        early = [k for k in range(12) if int(phase[k])]
        free = not gated and channel != "batch" and (w != "stay" or channel != "shared")
        for t in range(min(early)+1, 12):
            base = 4+t*period
            released = base-int(free and t in early)
            other = base-2*int(w == "move")
            # Check both time equations and identify the shortcut from the two offers.
            ends = []
            for wait, pair in enumerate((direct, hold)):
                x = released+wait
                done_a = x+1+retry*int(x == other and priority == "B")
                done_b = other+1+retry*int(x == other and priority == "A")
                ref.same(pair[0][t][:4], [base-int(t in early), wait, x, done_a])
                ref.same(pair[1][t][2:4], [other, done_b])
                ends.append((done_a, done_b))
            mark = (i, t)
            T.assertEqual(ends[0][0] < ends[1][0] and ends[0][1] <= ends[1][1],
                          released != other)
            if released != other:
                safe.add(mark)
            if t in early and free:
                chosen.add(mark)
            T.assertEqual(mark in chosen, actual[0][t][1] == 0)
            for tag, trail in [("window", actual), ("keep", hold)]:
                key = observation(trail[0], t)
                keys[tag].setdefault(key, set()).add(mark)
    ref.same(sorted(result), ["calm", "keep", "window"])
    ref.same(result["calm"], dict(zip(("all", "both"), by_calm)))
    for tag, values in keys.items():
        rows, robust, uncertain = [], set(), set()
        n_robust = n_ambiguous = 0
        for group in values.values():
            yes, no = group & safe, group-safe
            if not no:
                robust.update(group)
                n_robust += 1
            elif yes:
                n_ambiguous += 1
                uncertain.update(group)
            T.assertTrue(group <= chosen or group.isdisjoint(chosen))
            rows.append([*min(group), len(group), len(yes), int(group <= chosen),
                         list(min(yes)) if yes else None, list(min(no)) if no else None])
        counts = dict(groups=len(rows), decisions=sum(len(v) for v in values.values()),
                      safe=len(safe), robust_groups=n_robust, robust_decisions=len(robust),
                      mixed_groups=n_ambiguous, mixed_decisions=len(uncertain),
                      acted=len(chosen), hit=len(chosen & robust), missed=len(robust-chosen),
                      extra=len(chosen-robust), harmful_action=len(chosen-safe))
        ref.same(result[tag], {"counts": counts, "rows": sorted(rows)})
