"""Independent event queue, observation reconstruction and signed accounting."""

from collections import Counter
import csv
from io import StringIO


def check(value, detail):
    if not value:
        raise ArithmeticError(detail)


def agree(actual, wanted, context):
    for k, v in wanted.items():
        check(k in actual and actual[k] == str(v), (context, k, v, actual.get(k)))


def rows(text):
    return list(csv.DictReader(StringIO(text)))


def write(fields, values):
    fp = StringIO(newline="")
    out = csv.writer(fp, lineterminator="\n")
    out.writerow(fields.split())
    out.writerows(values)
    return fp.getvalue()


def read_table(data, tag, name):
    return rows(data[tag + "_" + name + ".csv"])


def events(data, tag):
    dates = read_table(data, tag, "arrivals")
    paths = read_table(data, tag, "traces")
    check(all(int(r["calendar"]) == j for j, r in enumerate(dates)), "time index")
    check(all(int(r["trace"]) == j for j, r in enumerate(paths)), "run index")
    times = [tuple(tuple(map(int, p.split("."))) for p in r["arrivalA_arrivalB"].split("/"))
             for r in dates]
    trails = [tuple(tuple(map(int, p)) for p in r["wait_queue_lag_AB"].split("/"))
              for r in paths]
    check(len(times) == len(set(times)) and len(trails) == len(set(trails)), "duplicate")
    return times, trails


def timeline(times, path, priority, shared):
    """Rebuild a single service queue in submission order.

    Each stored item here is (arrival, submission, start, end, observed).
    The board opens for all waiting reports on the first non-submission tick.
    """
    orders = []
    for i, (t, r) in enumerate(zip(times, path, strict=True)):
        check(len(t) == 2 and len(r) == 6, "width")
        for s in (0, 1):
            w = r[3 * s]
            check(w in (0, 1) and (i or not w), "wait")
            orders.append((t[s] + w, int(s != priority), i, s))
    notices = Counter(first for first, _, _, _ in orders)
    free = 0
    logs = [[], []]
    for submitted, rank, i, s in sorted(orders):
        if rank == 0 and notices[submitted] > 1:
            free = max(free, submitted) + 1
        start = max(free, submitted)
        end = free = start + 1
        receipt = end
        while shared and notices[receipt]:
            receipt += 1
        q, lag = path[i][3 * s + 1:3 * s + 3]
        check(q == start - submitted and lag == receipt - end, "queue or posting")
        check(i == len(logs[s]) and (not i or logs[s][-1][4] <= times[i][s]), "unseen")
        logs[s].append((times[i][s], submitted, start, end, receipt))
    return logs


def costs(row):
    items = [d - a for a, _, _, d, _ in row]
    outside = sum(s - a for a, s, _, _, _ in row)
    line = sum(k - s for _, s, k, _, _ in row)
    lag = [u - d for _, _, _, d, u in row]
    check(sum(items) == len(row) + outside + line, "accounting")
    return {"total": sum(items), "late": sum(t >= 3 for t in items), "worst": max(items),
            "wait": outside, "queue": line, "lag": sum(lag), "lagmax": max(lag)}


def compare(logs, ref):
    result = {}
    spoiled, benefit = 0, 0
    for s, label in enumerate("AB"):
        current = costs(logs[s])
        before = costs(ref[s])
        mask = 0
        for j, (x, y) in enumerate(zip(logs[s], ref[s], strict=True)):
            check(x[0] == y[0], "mismatched arrivals")
            if x[3] > y[3]:
                mask |= 1 << j
        result["slow" + label] = format(mask, "x")
        result["save" + label] = before["total"] - current["total"]
        spoiled += int(any(current[k] > before[k] for k in ("total", "worst", "late")))
        benefit += int(result["save" + label] > 0)
    result.update(harm=int(spoiled > 0), gain=int(not spoiled and benefit > 0),
                  joint=int(not spoiled and benefit == 2),
                  clean=int(result["slowA"] == result["slowB"] == "0"))
    return result


def check_run(row, trials, f, start):
    data = trials[row["rule"]]
    result = {"clear": max(v[3] for side in data for v in side),
              "first_stop": next((i for i, r in enumerate(data[f])
                                  if i >= start and r[1] == r[0]), "")}
    for side, label in zip(data, "AB"):
        result.update({k + label: v for k, v in costs(side).items()})
    for prefix, ref in (("keep_", "keep"), ("now_", "immediate")):
        result.update({prefix + k: v for k, v in compare(data, trials[ref]).items()})
    agree(row, result, (row["id"], row["rule"]))
    return result


def local(row):
    """Anonymize even the first arrival. Return only observable intervals."""
    return [(a - row[0][0], s - a, d - s, u - s) for a, s, k, d, u in row]


def difference(left, right):
    x, y = local(left), local(right)
    check(len(x) == len(y), "different horizon")
    for i in range(len(x)):
        if x[i][0] != y[i][0] or x[:i] != y[:i]:
            return i
    return ""


def deviations(row, w=5):
    series = [x[0] for x in row]
    gaps = [b - a for a, b in zip(series, series[1:])]
    out = [None] if row else []
    for j, d in enumerate(gaps):
        r = sorted(gaps[max(j - w, 0):j])
        out.append(r[(len(r) - 1) // 2] + r[len(r) // 2] - 2 * d if r else None)
    return out


def view_counts(histories):
    seen = {}
    decisions = waits = 0
    for rule, s, seq in histories:
        prefix = -1
        returned = -1
        for t, wait, duration, receipt in local(seq):
            # Older submissions can be reconstructed from their prior votes.
            key = (rule, prefix, returned, t)
            node = seen.setdefault(key, [len(seen), wait, 0])
            check(node[1] == wait, ("same observation", rule))
            node[2] |= 1 << s
            prefix = node[0]
            returned = t + wait + duration, t + wait + receipt
            decisions += 1
            waits += wait
    return decisions, len(seen), sum(x[2] == 3 for x in seen.values()), waits
