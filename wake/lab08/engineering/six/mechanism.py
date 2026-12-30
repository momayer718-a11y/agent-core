"""Finite checks of the proposed clock explanation, never used by a reader."""

from review import check, events, read_table, write


def forecast(data, tag):
    rows = read_table(data, tag, "safety")
    detail = read_table(data, tag, "pairs")
    answers = []
    for q, r in zip(rows, detail, strict=True):
        check((q["id"], q["rule"]) == (r["id"], r["rule"]), "safety order")
        if r["rule"] != "floor":
            continue
        k, phase, d, e, h, u = [int(r[f]) for f in ("cycle", "phase", "period", "event", "tail",
                                                       "other")]

        def closed(day):
            return k > 0 and day % k == phase

        t = 8 + d * e
        ready = r["old"] == r["advance"] == "2" and not closed(t)
        hit = ready and u in (0, 1)
        err = ready and u == 2
        work = hit and u == 0
        notice = work and closed(t + 2)
        later = notice and not any(closed(t + d * i + 1) for i in range(1, h + 1))
        complete = later and closed(8 + d * 7 + 2)
        predicted = list(map(int, [hit, err, work, notice, later, complete, notice]))
        actual = [int(r["hit"]), int(r["false_stop"])]
        actual += [int(q[name]) for name in ("cost_clean", "lag_clean", "through",
                                             "lifetime", "known_clean")]
        answers.append((r["id"], *predicted, sum(a != b for a, b in zip(actual, predicted))))
    return write("id hit false_stop work notice later lifetime known mistakes", answers)


def witnesses(data, tag):
    dates, paths = events(data, tag)
    keep = [r for r in read_table(data, tag, "runs") if r["rule"] == "keep"]
    index, pending = {}, []
    for c, r in zip(read_table(data, tag, "cases"), keep, strict=True):
        check(c["id"] == r["id"] and c["arm"] == r["arm"], "matched run")
        s = 1 - int(c["first"])
        clock = dates[int(c["calendar"])]
        seq = paths[int(r["trace"])]
        key = tuple(c[v] for v in ("period", "first", "old", "advance", "cycle", "phase"))
        # Include actual timestamps, without revealing other work.
        own = tuple((t[s], *w[3*s:3*s+3]) for t, w in zip(clock, seq, strict=True))
        if c["arm"] == "0":
            index[key, c["other"]] = c["id"], own
        else:
            pending.append((key, c, own))
    pairs = []
    for key, site, record in pending:
        same = index[key, site["other"]][1] == record
        i, match = index[key, site["advance"]]
        pairs.append([site["id"], site["other"], i, site["advance"], int(same),
                      int(match == record)])
    return write("shifted other aligned matched_other direct equal", pairs)
