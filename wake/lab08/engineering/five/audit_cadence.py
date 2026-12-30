"""Cross-check the third experiment with backwards decisions and an event queue."""

from collections import Counter, defaultdict
from itertools import product

from audit_site import agree, allocate, assess, csv_output, csv_rows, ensure, jobs_for, wait_from_last


METHODS = ("now erase always onlyA onlyB one three wrong lag confirm confirm3 "
           "rollW rollC repair").split()


def consecutive(past, span):
    if not past:
        return 0
    final = max(k for k, (a, s, *_) in enumerate(past) if a == s)
    if final < 2 or len(past) - final > span:
        return 0
    elapsed = [f - s for a, s, _, f in past]
    for i in (final - 1, final):
        if past[i][0] != past[i][1] or elapsed[i] < min(elapsed[:i]) + 2:
            return 0
    return int(all(elapsed[i] == min(elapsed[:i + 1]) for i in range(final + 1, len(past))))


def repeat(work, order, method, previous, repair):
    stream = {s: [] for s in "AB"}
    free = 0
    for i, pair in enumerate(work):
        ready = {}
        for s in "AB":
            own = stream[s]
            if method in ("rollW", "rollC"):
                source = previous["wrong" if method == "rollW" else "confirm"][s]
                j = i - 1 if i > 1 else (-1 if i == 1 else 0)
                wait = source[j][1] - source[j][0]
            elif method in ("confirm", "confirm3"):
                wait = consecutive(own, 1 if method == "confirm" else 3)
            elif method == "lag":
                wait = wait_from_last("three", own[:-1])
            elif method in ("onlyA", "onlyB", "always"):
                wait = int(i > 0 and method in ("always", "only" + s))
            elif method == "repair":
                wait = wait_from_last("three" if (pair[s], s, i) == repair else "wrong", own)
            else:
                wait = wait_from_last(method, own)
            ready[s] = pair[s] + wait
        allocation, free = allocate(ready, order[i % len(order)], 1, free)
        for s, a in pair.items():
            start = allocation[s]
            stream[s].append((a, ready[s], start, start + 1))
    return stream


def events(row):
    return tuple((a[1] - a[0], b[1] - b[0]) for a, b in zip(row["A"], row["B"]))


def edit_point(wrong):
    events = []
    for s in "AB":
        for i, (a, sub, *_) in enumerate(wrong[s]):
            if sub - a != wait_from_last("three", wrong[s][:i]):
                events.append((a, s, i))
                break
    return min(events, default=None)


def check_match(row, histories, length, point):
    wrong, confirm, lag = [events(histories[s]) for s in ("wrong", "confirm", "lag")]
    stop = 2 + length
    first = next((j for j in range(len(wrong)) if wrong[j] != confirm[j]), "")
    fields = dict(confirm_pressure=int(wrong[:stop] == confirm[:stop]),
                  confirm_all=int(wrong == confirm), lag_pressure=int(wrong[:stop] == lag[:stop]),
                  lag_all=int(wrong == lag), first_difference=first, edited_side="",
                  edited_tick="", own_delta="", other_delta="", full_delta="")
    if point:
        tick, k, j = point
        diff = {s: [y[-1] - x[-1] for x, y in zip(histories["wrong"][s], histories["repair"][s])]
                for s in "AB"}
        ensure(not any(v for s in "AB" for v in diff[s][:j]), "edit disturbed history")
        fields.update(edited_side=k, edited_tick=tick, own_delta=diff[k][j],
                      other_delta=diff["B" if k == "A" else "A"][j],
                      full_delta=sum(map(sum, diff.values())))
    agree(row, fields, "match")


def check_gap(row, plain, current, gap, key, i):
    a, b = events(plain), events(current)
    j = gap + 1
    ensure(a[:j + 1] == b[:j + 1], "advance reaction")
    def service(run):
        return [run[k][j][3] - run[k][j][1] for k in "AB"]
    later = [m for m in range(len(a)) if a[m] != b[m]]
    agree(row, dict(id=i, base=i - (gap - 3), policy=key, position=gap,
                    waits=sum(a[j]), equal_elapsed=int(service(plain) == service(current)),
                    action_changed=int(bool(later)), first_change=min(later, default="")), "gap")


def audit(data, held):
    sample = "check" if held else "cycle"
    get = lambda k: csv_rows(data[f"{sample}_{k}.csv"])
    cases = get("cases")
    calendars, tapes = get("arrivals"), get("traces")
    runs, comparison = iter(get("runs")), iter(get("match"))
    disruptions = iter(get("break")) if held else iter(())
    lengths, exceptions = (range(13, 25), (0, 4, 5, 6)) if held else (range(1, 13), (0,))
    factors = product(lengths, ("A", "B"), ("A", "B", "AB", "BA"), range(-2, 3), exceptions)
    groups = defaultdict(Counter)
    totals = Counter()
    for i, (pars, case) in enumerate(zip(factors, cases, strict=True)):
        length, fixed, order, shift, gap = pars
        agree(case, dict(id=i, length=length, fixed=fixed, order=order,
                         tail_shift=shift, pause=gap), "third grid")
        work = jobs_for((1, fixed, order, 2, length, 8, shift))
        if gap:
            work[gap + 1]["B" if fixed == "A" else "A"] += 2
        expected = "/".join(str(job["A"]) + "." + str(job["B"]) for job in work)
        ensure(calendars[int(case["calendar"])]["arrivalA_arrivalB"] == expected, "different order")
        histories = {}
        point = None
        for m in METHODS:
            line = next(runs)
            agree(line, {"id": i, "policy": m}, "trial index")
            records = repeat(work, order, m, histories, point)
            histories[m] = records
            if m == "wrong":
                point = edit_point(records)
            seq = tapes[int(line["trace"])]["outsideA_queueA_outsideB_queueB"].split("/")
            ensure(len(seq) == len(work), "missing work")
            for s, start in zip("AB", (0, 2)):
                for r, code in zip(records[s], seq):
                    ensure(r[1] - r[0] == int(code[start]) and
                           r[2] - r[1] == int(code[start + 1]), "wrong action or queue")
            stats = assess(records, histories["now"])
            agree(line, stats, (i, m))
            bucket = {k: v for k, v in stats.items() if type(v) is int}
            bucket.update(n=1, jobs=2 * len(work))
            for label in ("all", "fixed" if order in ("A", "B") else "turns"):
                for key in ("length", "tail_shift", "all"):
                    level = "*" if key == "all" else case[key]
                    groups[str(gap), label, m, key, level].update(bucket)
            totals["jobs"] += 2 * len(work)
            totals["runs"] += 1
        match = next(comparison)
        ensure(int(match["id"]) == i, "missing comparison")
        check_match(match, histories, length, point)
        if not gap:
            reference = histories
        else:
            for key in ("three", "wrong", "lag", "confirm", "confirm3"):
                check_gap(next(disruptions), reference[key], histories[key], gap, key, i)
                totals["paired"] += 1
    ensure(all(next(reader, None) is None for reader in (runs, comparison, disruptions)), "extra runs")
    fields = ("pause", "group", "policy", "factor", "level")
    for r in get("summary"):
        values = groups.pop(tuple(r[f] for f in fields))
        agree(r, {k: values[k] for k in r if k not in fields}, "summary")
    ensure(not groups, "missing summaries")
    return csv_output(["sample", "cases", "runs", "jobs", "gap_comparisons"],
                      [[sample, len(cases), totals["runs"], totals["jobs"], totals["paired"]]])
