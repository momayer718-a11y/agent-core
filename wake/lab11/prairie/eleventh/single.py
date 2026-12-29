"""Closed west edge, except for the injection port."""
from collections import Counter
import json
from board import Board, designs, grade, streak, LOST, KEPT


def save(obj):
    print(json.dumps(obj, sort_keys=True, separators=(",", ":")), flush=True)


def measure(h, w, r):
    plate = Board(h, w, r)
    leak = Board(h, w, r, east=LOST)
    stop = Board(h, w, r, east=KEPT)
    table = plate.table()
    ends = set()
    census, after = Counter(), Counter()
    counts, cross, lengths, examples = Counter(), Counter(), Counter(), {}
    for x, u in enumerate(table):
        assert u.exit == r
        ends.add(u.end)
        census[u.time, u.hole, u.touches, u.length] += 1
        c = table[u.end]
        after[c.time, c.hole, c.touches, c.length] += 1
        counts["total"] += 1
        counts[("none", "once", "several")[min(2, u.touches)]] += 1
        if not u.touches:
            continue
        assert u.time >= 2*w
        gap, caught = leak.flight(x), stop.flight(x)
        assert (gap.exit, caught.exit) == (LOST, KEPT)
        assert gap.length == caught.length == u.time
        assert (gap.touches, caught.touches) == (0, 1)
        assert gap.end == caught.end == u.cut
        assert (caught.time, caught.hole) == (u.time, u.hole)
        if u.touches != 1:
            continue
        g = table[gap.end]
        a, b = grade(u, c), grade(u, g)
        key = a + "/" + b
        cross[key] += 1
        examples.setdefault(key, x)
        run = streak(table, u)
        lengths[run] += 1
        assert (run != 0) == (a == "fast")
        if a == "fast" and c.time == 2*w:
            counts["floor_fast"] += 1
        if a == "fast" and b != "fast":
            counts["only"] += 1
            examples.setdefault("only", x)
            if c.time == 2*w:
                counts["floor_only"] += 1
            if b in ("tie", "slow"):
                counts["strict"] += 1
                examples.setdefault("strict", x)
        if run > counts["longest"]:
            counts["longest"] = run
            examples["longest"] = x
        if run < 0:
            counts["forever"] += 1
            examples.setdefault("forever", x)
    counts["distinct"] = len(ends)
    counts["unchanged_hist"] = int(census == after)
    assert len(ends) == plate.size and census == after
    assert sum(lengths.values()) == sum(cross.values()) == counts["once"]
    return dict(dims=[h,w,r], n=counts, pair=cross, run=lengths, first=examples)


def main():
    totals, pairs, runs = Counter(), Counter(), Counter()
    first = {}
    longest = -1
    for dims in designs():
        row = measure(*dims)
        save(row)
        n = row["n"]
        totals.update({k:v for k,v in n.items() if k != "longest"})
        pairs.update(row["pair"])
        runs.update(row["run"])
        for key, x in row["first"].items():
            if key != "longest" or n["longest"] > longest:
                if key == "longest":
                    longest = n["longest"]
                    first[key] = [*dims, x]
                first.setdefault(key, [*dims, x])
    totals["longest"] = max([0, longest])
    save(dict(dims="all", n=totals, pair=pairs, run=runs, first=first))


if __name__ == "__main__":
    main()
