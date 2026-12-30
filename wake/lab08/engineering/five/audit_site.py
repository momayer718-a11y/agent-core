"""Independent reader, single-server event scheduler and job-by-job accounting."""

from collections import Counter, defaultdict
import csv
from io import StringIO
from itertools import product


METHODS = "now always onlyA onlyB erase one three keep wrong rotate splice".split()


def ensure(ok, message):
    if not ok:
        raise ArithmeticError(message)


def csv_rows(text):
    return list(csv.DictReader(StringIO(text)))


def csv_output(header, records):
    fp = StringIO(newline="")
    writer = csv.writer(fp, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(records)
    return fp.getvalue()


def agree(row, expected, label):
    for key, x in expected.items():
        ensure(row[key] == str(x), (label, key, row[key], x))


def spec(held):
    lengths = [6, 13, 22] if held else [4, 9, 14]
    sizes = [5, 18] if held else [3, 12]
    initial = [2, 0] if held else [2]
    for r, fixed, pref, start, n, m, lag in product(
            (0, 1, 2), ("A", "B"), ("A", "B", "AB", "BA"), initial,
            lengths, sizes, (-2, -1, 0, 1, 2)):
        yield r, fixed, pref, start, n, m, lag


def jobs_for(params):
    _, fixed, _, start, n, m, lag = params
    jobs = []
    for i in range(start + n + m):
        delta = (2 if i == 0 else -2) if i < start else (lag if i >= start + n else 0)
        t = 3 + i * 12
        jobs.append({k: t + (k != fixed) * delta for k in ("A", "B")})
    return jobs


def wait_from_last(mode, own, correction=None):
    # Reconstruct a decision backwards from the last immediate action,
    # without replaying the original credit update.
    if not own or mode in ("erase", "now"):
        return 0
    d = [job[3] - job[1] for job in own]
    if mode == "wrong":
        d.insert(0, d.pop())
    if correction is not None and correction < len(d):
        d[correction] = min(d[:correction])
    instant = max(j for j, row in enumerate(own) if row[0] == row[1])
    if instant == 0 or d[instant] <= min(d[:instant]) + 1:
        return 0
    after = len(own) - instant - 1
    if mode != "keep" and after >= (1 if mode == "one" else 3):
        return 0
    return int(all(d[i] <= min(d[:i]) for i in range(instant + 1, len(d))))


def allocate(ready, priority, loss, free):
    # Sort live requests by submission. A simultaneous pair incurs one outage.
    if len(set(ready.values())) == 1:
        free = max(free, ready["A"] + loss)
    service = {}
    for k in sorted(ready, key=lambda s: (ready[s], s != priority)):
        at = max(free, ready[k])
        service[k] = at
        free = at + 1
    return service, free


def replay(params, arrivals, mode, primary, edited):
    histories = {"A": [], "B": []}
    loss, _, pref, *_ = params
    free = 0
    for i, pair in enumerate(arrivals):
        ready = {}
        for k in "AB":
            now, past = pair[k], histories[k]
            ensure(not past or past[-1][3] <= now, "future completion")
            if mode in ("always", "onlyA", "onlyB"):
                wait = int(i > 0 and mode in ("always", "only" + k))
            elif mode == "rotate" and i > 0:
                a, s, _, _ = primary[k][i - 1 if i > 1 else -1]
                wait = s - a
            else:
                correction = edited[1] - 1 if mode == "splice" and edited and edited[0] == k else None
                wait = wait_from_last(mode, past, correction)
            ready[k] = now + wait
        active, free = allocate(ready, pref[i % len(pref)], loss, free)
        for k in "AB":
            histories[k].append((pair[k], ready[k], active[k], active[k] + 1))
    return histories


def first_change(rows):
    events = [(a, k, i) for k in "AB" for i, (a, s, _, _) in enumerate(rows[k]) if a != s]
    return min(events)[1:] if events else None


def assess(current, baseline):
    result = {}
    gains, damaged, slower = [], [], []
    changed, starts, occupancy = [], [], set()
    for k in "AB":
        new, ref = current[k], baseline[k]
        durations, old = [], []
        out = queue = 0
        bad = 0
        for i, (job, base) in enumerate(zip(new, ref, strict=True)):
            a, sub, start, done = job
            ensure(a == base[0] and a <= sub <= start < done == start + 1, "time order")
            ensure(start not in occupancy and sub - a <= 1 and (i or a == sub), "capacity or first")
            occupancy.add(start)
            out += sub - a
            queue += start - sub
            durations.append(done - a)
            old.append(base[3] - a)
            if done > base[3]:
                bad += 2 ** i
            if sub != base[1]:
                starts.append((a, k + str(i)))
            if done != base[3]:
                changed.append((a, k + str(i)))
        late = len([t for t in durations if t >= 3])
        saved = sum(old) - sum(durations)
        for field, v in zip(("total", "worst", "late", "outside", "queue", "slower", "save"),
                            (sum(durations), max(durations), late, out, queue, f"{bad:x}", saved)):
            result[field + k] = v
        gains.append(saved)
        slower.append(bad)
        damaged.append(saved < 0 or max(durations) > max(old) or late > sum(x > 2 for x in old))
        ensure(sum(durations) == len(new) + out + queue, "cost")
    total = sum(gains)
    both = all(x > 0 for x in gains) and not any(damaged)
    result.update(net=total, both=int(both), clean=int(not any(slower)),
                  both_clean=int(both and not any(slower)), harmed=int(any(damaged)),
                  harmed_both=int(all(damaged)), transfer=int(total == 0 and any(x < 0 for x in gains)),
                  net_harm=int(total > 0 and any(damaged)), acts=int(bool(starts)),
                  effect=int(bool(changed)), first_action=min(starts, default=(0, ""))[1],
                  first_effect=min(changed, default=(0, ""))[1], clear=max(occupancy) + 1)
    return result


def check_edit(row, primary, alternate, edit):
    if not edit:
        ensure(not any(v for k, v in row.items() if k != "id") and primary == alternate, "no edit")
        return
    who, n = edit
    other = "B" if who == "A" else "A"
    ensure(all(primary[k][:n] == alternate[k][:n] for k in "AB"), "changed prior jobs")
    past = primary[who][:n]
    old, new = primary[who][n], alternate[who][n]
    diff = sum(y[-1] - x[-1] for k in "AB" for x, y in zip(primary[k], alternate[k]))
    agree(row, dict(side=who, round=n, tick=old[0], previous_elapsed=past[-1][3] - past[-1][1],
                    replacement=min(f - s for _, s, _, f in past[:-1]), old_wait=old[1] - old[0],
                    new_wait=new[1] - new[0], own_delta=new[-1] - old[-1],
                    other_delta=alternate[other][n][-1] - primary[other][n][-1],
                    total_delta=diff), "change one prior completion")


def independent(data, held):
    prefix = "hold" if held else "dev"
    get = lambda what: csv_rows(data[f"{prefix}_{what}.csv"])
    cases, slots, lines = get("cases"), get("arrivals"), get("traces")
    trials, forks = iter(get("runs")), iter(get("splice"))
    rollup = defaultdict(Counter)
    total = Counter()
    for i, (params, c) in enumerate(zip(spec(held), cases, strict=True)):
        fields = "reset fixed order warm clash tail offset".split()
        agree(c, {"id": i, **dict(zip(fields, params))}, "scenario")
        work = jobs_for(params)
        raw = "/".join(str(pair["A"]) + "." + str(pair["B"]) for pair in work)
        ensure(slots[int(c["calendar"])]["arrivalA_arrivalB"] == raw, "calendar")
        primary = edit = None
        results = {}
        for method in METHODS:
            row = next(trials)
            ensure((row["id"], row["policy"]) == (str(i), method), "row order")
            history = replay(params, work, method, primary, edit)
            results[method] = history
            if method == "three":
                primary = history
                edit = first_change(primary)
            pairs = []
            for a, b in zip(history["A"], history["B"]):
                pairs.append("".join(str(j[1] - j[0]) + str(j[2] - j[1]) for j in (a, b)))
            ensure(lines[int(row["trace"])]["outsideA_queueA_outsideB_queueB"] == "/".join(pairs),
                   ("physical trace", i, method))
            values = assess(history, results["now"])
            agree(row, values, (i, method))
            if method == "rotate":
                for side in "AB":
                    ensure(values["outside" + side] == sum(s - a for a, s, _, _ in primary[side]),
                           "unmatched waits")
            if params[0] == 0:
                ensure(values["net"] <= 0, "zero reset lower bound")
            count = {k: v for k, v in values.items() if type(v) is int}
            count.update(n=1, jobs=2 * len(work))
            for field in ("all", "clash", "order", "fixed", "tail", "offset"):
                level = "*" if field == "all" else c[field]
                rollup[c["warm"], c["reset"], method, field, level].update(count)
            total["work"] += 2 * len(work)
            total["attempts"] += 1
            total["events"] += values["outsideA"] + values["outsideB"]
        fork = next(forks)
        ensure(fork["id"] == str(i), "splice index")
        check_edit(fork, primary, results["splice"], edit)
        total["forks"] += int(edit is not None)
    ensure(next(trials, None) is None and next(forks, None) is None, "extra trials")
    keys = "warm reset policy factor level".split()
    for s in get("summary"):
        group = rollup.pop(tuple(s[k] for k in keys))
        agree(s, {k: group[k] for k in s if k not in keys}, "group totals")
    ensure(not rollup, "missing group")
    return csv_output(["sample", "sites", "runs", "jobs", "wait_beats", "first_switches"],
                      [[prefix, len(cases), total["attempts"], total["work"],
                        total["events"], total["forks"]]])
