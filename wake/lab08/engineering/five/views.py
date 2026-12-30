"""Apply the engineering module to the completed logs. Audit visible inputs."""

from collections import Counter, defaultdict

from audit_site import csv_rows, csv_output, ensure
from localpast import prefixes


def read_trace(schedule, code):
    jobs, times = {}, {}
    for i, (pair, steps) in enumerate(zip(schedule.split("/"), code.split("/"), strict=True)):
        for s, value in enumerate(pair.split(".")):
            side = "AB"[s]
            key = side + str(i)
            arrival = int(value)
            submit = arrival + int(steps[2 * s])
            start = submit + int(steps[2 * s + 1])
            jobs[key] = [side, arrival, 1, 2]
            times[key] = [submit, start, start + 1]
    return jobs, times


def visible(data, prefix):
    get = lambda k: csv_rows(data[f"{prefix}_{k}.csv"])
    cases = get("cases")
    calendars = [x["arrivalA_arrivalB"] for x in get("arrivals")]
    traces = [x["outsideA_queueA_outsideB_queueB"] for x in get("traces")]
    by_rule = defaultdict(list)
    for row in get("runs"):
        case = cases[int(row["id"])]
        by_rule[row["policy"]].append((int(case["calendar"]), int(row["trace"])))
    summary = []
    for rule, pairs in sorted(by_rule.items()):
        seen = defaultdict(int)
        total = 0
        observed = Counter(pairs)
        for (cid, idx), repetitions in observed.items():
            jobs, times = read_trace(calendars[cid], traces[idx])
            views = prefixes(jobs, times)
            for k, record in views.items():
                side, now = jobs[k][:2]
                prior = record["returned"]
                ensure(record["arrived"] == prior + [k], "unexpected unfinished job")
                ensure(all(jobs[j][0] == side and times[j][2] <= now for j in prior), "illegal view")
                # Remove all names, including the worker's own. For this check
                # even previous waits are omitted. Keep only arrivals and returns.
                view = now, tuple((jobs[j][1], times[j][2]) for j in prior)
                action = times[k][0] - now
                seen[view] |= (1 << action) | (4 if side == "A" else 8)
                total += repetitions
        contradictions = sum((mask & 3) == 3 for mask in seen.values())
        across = sum((mask & 12) == 12 for mask in seen.values())
        if rule in ("three", "one", "keep", "erase", "wrong", "now", "always"):
            ensure(not contradictions, "same local input, different action")
        summary.append([rule, total, len(seen), across, contradictions])
    return csv_output(["policy", "decisions", "views", "both_sides", "different_actions"], summary)
