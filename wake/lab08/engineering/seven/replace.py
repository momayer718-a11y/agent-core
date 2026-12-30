"""Post-run attribution to later waited jobs, restricted to frozen histories."""

import csv
from io import StringIO

from archive import Sheet
from plant import require
from scope import Map, query


def merge(*maps):
    merged = Map()
    merged.good = [0] * 4
    merged.bad = [0] * 4
    for book in maps:
        for n, (x, y) in enumerate(zip(book.good, book.bad, strict=True)):
            merged.good[n] |= x
            merged.bad[n] |= y
    return merged


def analyze(i, xs, silent, once, ideal, event, action):
    early = later = same = fork = None
    both, added, skipped, mark = Map(), Map(), Map(), Map()
    extra = {}
    lost = 0
    end = len(xs) - 5
    for j in range(4, len(xs)):
        key = query(xs[j - 4:j], xs[j])
        q, a = silent[j], once[j]
        b, w = q[0], a[0]
        if b != w and fork is None:
            fork = j
        focus = merge(both, added)
        if fork == j or j >= end:
            untouched = merge(both, skipped)
            raw = untouched.choose(key)[1]
            after = focus.choose(key)[1]
            full = merge(focus, mark).choose(key)[1]
            require((b, w) == (raw, full), "factual actions")
            if fork == j:
                require(early is not None and early < j and after == b, "not caused by mark")
            if j >= end:
                common = both.choose(key)[1]
                pooled = merge(focus, skipped).choose(key)[1]
                ready = later is not None and later < j
                require(not ready or after == w, "mark still required")
                eligible = (fork is not None and fork < j and ready and b != w)
                group = int(eligible and common == raw == b and pooled == after == w)
                mask = 0
                if group:
                    for h, (other, fast) in extra.items():
                        test = merge(untouched)
                        test.add(other, fast)
                        if test.choose(key)[1] == w:
                            mask |= 1 << h
                action.append(i, j - end, b, w, ideal[j][0], int(ready), common,
                              after, raw, pooled, group, format(mask, "x"))
        if early is None and not b and q[2] > 1:
            early = j
            mark.add(key, False)
        if b and w:
            require(q == a, "different ordinary returns")
            both.add(key, a[2] == 0)
        elif w:
            extra[j] = (key, a[2] == 0)
            added.add(*extra[j])
        elif b:
            skipped.add(key, q[2] == 0)
            lost += 1
        if early is not None and j > early and w and a[2] > 0:
            if same is None and xs[j - 4:j + 1] == xs[early - 4:early + 1]:
                same = j
            if later is None:
                negative = merge(both, added).bad
                if all((x & y) == x for x, y in zip(mark.bad, negative, strict=True)):
                    later = j
    event.append(i, early, fork, later, same, len(extra), lost)


def examine(data, tag):
    def read(name):
        return csv.DictReader(StringIO(data[tag + "_" + name + ".csv"]))

    per_day = Sheet("id first fork covered identical added skipped")
    tail = Sheet("id pos quiet once target covered common with_a with_b both group switches")
    meters = [tuple(tuple(map(int, x.split(".")[4:])) for x in r["starts_ready_meters"].split("/"))
              for r in read("journeys")]
    tapes = [tuple(tuple(map(int, e)) for e in r["wait_press_collection"].split("/"))
             for r in read("traces")]
    paths = {(r["id"], r["rule"]): tapes[int(r["tape"])] for r in read("runs")}
    for r in read("cases"):
        i = r["id"]
        analyze(i, meters[int(r["plan"])], paths[i, "quiet"], paths[i, "once"],
                paths[i, "oracle"], per_day, tail)
    return {tag + "_marks.csv": per_day.text(), tag + "_cells.csv": tail.text()}
