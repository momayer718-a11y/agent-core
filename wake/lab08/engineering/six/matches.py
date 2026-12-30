"""Match each shifted schedule with a still-needed one using complete F records."""

from collections import defaultdict

from review import check, events, local, read_table, timeline, write


def aliases(data, tag):
    schedules, strips = events(data, tag)
    cases = read_table(data, tag, "cases")
    active = [r for r in read_table(data, tag, "runs") if r["rule"] == "keep"]
    groups = defaultdict(list)
    queries = []
    for c, r in zip(cases, active, strict=True):
        i, p = int(c["id"]), int(c["first"])
        check(c["id"] == r["id"] and c["arm"] == r["arm"], "unexpected pair")
        logs = timeline(schedules[int(c["calendar"])], strips[int(r["trace"])], p, True)
        signature = tuple(local(logs[1 - p]))
        # Hold all factors except the other party's one-off move fixed.
        key = tuple(c[k] for k in ("period", "first", "width", "reset", "advance", "event", "tail"))
        if c["arm"] == "0":
            groups[key, signature].append((i, c["other"]))
        else:
            queries.append((i, c["other"], key, signature))
    output = []
    for i, u, key, signature in queries:
        hits = groups[key, signature]
        match = next((x for x in hits if x[0] == i), min(hits, default=("", "")))
        output.append((i, u, *match, len(hits), int(i == match[0])))
    return write("shifted advanceP aligned otherP candidates direct", output)
