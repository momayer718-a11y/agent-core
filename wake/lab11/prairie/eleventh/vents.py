"""Change only the set of open west ports. Retain the same injection port."""
from collections import Counter
from board import Board, designs, grade, streak, LOST, KEPT
from single import save


def layouts():
    for h, w, r in designs():
        for mask in range(1 << h):
            if (mask >> r) & 1 and mask != 1 << r:
                yield h, w, r, mask


def outlets(h, mask):
    return [i for i in range(h) if (mask >> i) & 1]


def orbit(table, start):
    states = []
    index = {}
    x = start
    while x not in index:
        index[x] = len(states)
        states.append(x)
        x = table[x].end
    return states, index[x]


def global_grade(base, second):
    if second.time < 0:
        return "miss"
    if second.time == base.time:
        return "tie"
    return "fast" if second.time < base.time else "slow"


def measure(h, w, r, mask):
    open_rows = outlets(h, mask)
    plate = Board(h, w, r, open_rows)
    leak = Board(h, w, r, open_rows, LOST)
    kept = Board(h, w, r, open_rows, KEPT)
    table = plate.table()
    images = {(t.exit, t.end) for t in table}
    assert len(images) == plate.size
    count, cross, any_hole, lengths = Counter(), Counter(), Counter(), Counter()
    first, selected = {}, []
    count["distinct"] = len({t.end for t in table})
    count["lost_values"] = plate.size - count["distinct"]
    count["layouts"] = 1
    count["merging"] = int(count["lost_values"] > 0)
    for x, u in enumerate(table):
        assert u.exit in open_rows
        count["total"] += 1
        count[("none", "once", "several")[min(2, u.touches)]] += 1
        if u.touches != 1:
            continue
        gap = leak.flight(x)
        caught = kept.flight(x)
        assert u.time >= 2*w and gap.length == caught.length == u.time
        assert gap.end == caught.end == u.cut and gap.touches == 0
        assert (caught.time, caught.hole, caught.touches) == (u.time, u.hole, 1)
        c, g = table[u.end], table[gap.end]
        a, b = grade(u, c), grade(u, g)
        key = a + "/" + b
        cross[key] += 1
        first.setdefault(key, x)
        any_hole[global_grade(u,c) + "/" + global_grade(u,g)] += 1
        run = streak(table, u)
        lengths[run] += 1
        assert (a == "fast") == (run != 0)
        if run > count["longest"]:
            count["longest"] = run
            first["longest"] = x
        if a != "fast":
            continue
        if c.time == 2*w:
            count["floor_fast"] += 1
        if b != "fast":
            first.setdefault("only", x)
            count["only"] += 1
            if c.time == 2*w:
                count["floor_only"] += 1
            if b in ("tie", "slow"):
                count["strict"] += 1
                first.setdefault("strict", x)
        if run >= 0:
            continue
        path, mu = orbit(table, x)
        assert mu > 0
        enter, back = table[path[mu-1]], table[path[-1]]
        assert enter.end == back.end and enter.exit != back.exit
        assert all(grade(u, table[y]) == "fast" for y in path[1:])
        one = all(table[y].touches == 1 for y in path[1:])
        shorter = all(table[y].length <= u.length for y in path[1:])
        tags = ["forever"]
        if b != "fast":
            selected.append(x)
            tags.append("only_forever")
        if b in ("tie", "slow"):
            tags.append("strict_forever")
        if b == "tie":
            tags.append("tie_forever")
        for tag in tags:
            count[tag] += 1
            first.setdefault(tag, x)
            for label, passes in (("_one", one), ("_budget", shorter),
                                  ("_both", one and shorter)):
                if passes:
                    count[tag + label] += 1
                    first.setdefault(tag + label, x)
    assert sum(lengths.values()) == sum(cross.values()) == sum(any_hole.values())
    assert sum(cross.values()) == count["once"]
    assert len(selected) == count["only_forever"]
    return dict(dims=[h,w,r,mask], n=count, pair=cross, any=any_hole,
                run=lengths, first=first, selected=selected)


def main():
    n, pair, free, run = Counter(), Counter(), Counter(), Counter()
    first = {}
    best = 0
    for layout in layouts():
        row = measure(*layout)
        save(row)
        counts = row["n"]
        n.update({k:v for k,v in counts.items() if k != "longest"})
        pair.update(row["pair"])
        free.update(row["any"])
        run.update(row["run"])
        for k, x in row["first"].items():
            if k == "longest" and counts[k] > best:
                best = counts[k]
                first[k] = [*layout, x]
            first.setdefault(k, [*layout, x])
    n["longest"] = best
    save(dict(dims="all", n=n, pair=pair, any=free, run=run, first=first))


if __name__ == "__main__":
    main()
