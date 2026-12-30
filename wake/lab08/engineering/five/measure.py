"""Outside-only scoring. Preserve the original arrivals and the cost of waiting."""

import csv
from io import StringIO
from collections import Counter, defaultdict

from starter import Site, POLICIES, compact, contrasts, grid, calendar, require


def table(fields, rows):
    buf = StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(fields)
    writer.writerows(rows)
    return buf.getvalue()


def metrics(row):
    durations = [f - a for a, _, f in row]
    return (sum(durations), max(durations), sum(t > 2 for t in durations),
            sum(s - a for a, s, _ in row), sum(f - 1 - s for _, s, f in row))


def first(values):
    return min(values, default="")


def grade(base, trial):
    require(tuple(map(len, base)) == tuple(map(len, trial)), "job count")
    before, after = list(map(metrics, base)), list(map(metrics, trial))
    gains = []
    losses = []
    decisions, effects, slower = [], [], []
    for side, (old, new) in enumerate(zip(base, trial)):
        lag = 0
        for i, ((a, s, f), (b, sub, end)) in enumerate(zip(old, new)):
            require(a == b and sub in (a, a + 1) and sub < end, "work changed")
            if sub != s:
                decisions.append((a, side, i))
            if end != f:
                effects.append((a, side, i))
            lag |= int(end > f) << i
        slower.append(format(lag, "x"))
        x, y = before[side], after[side]
        gains.append(x[0] - y[0])
        losses.append(any(b > a for a, b in zip(x[:3], y[:3])))
    net = sum(gains)
    both = int(min(gains) > 0 and not any(losses))
    clean = int(slower == ["0", "0"])
    changed = int(bool(effects))
    first_decision, first_effect = first(decisions), first(effects)

    def code(event):
        return "AB"[event[1]] + str(event[2]) if event else ""

    return (*after[0], *after[1], *slower, *gains, net, both, clean, int(both and clean),
            int(any(losses)), int(all(losses)), int(net == 0 and min(gains) < 0),
            int(net > 0 and any(losses)), int(bool(decisions)), changed,
            code(first_decision), code(first_effect),
            max(row[-1][2] for row in trial))


METRICS = ("totalA worstA lateA outsideA queueA totalB worstB lateB outsideB queueB "
           "slowerA slowerB saveA saveB net both clean both_clean harmed harmed_both "
           "transfer net_harm acts effect first_action first_effect clear").split()
SUM = ("n jobs totalA totalB outsideA outsideB queueA queueB lateA lateB saveA saveB "
       "net both clean both_clean harmed harmed_both transfer net_harm acts effect").split()


def build(held=False):
    prefix = "hold" if held else "dev"
    cases = list(grid(held))
    require(len(cases) == len(set(cases)) == (1440 if held else 720), "denominator")
    schedules, lines = {}, {}
    metadata, results, forks = [], [], []
    counts = defaultdict(Counter)
    for index, c in enumerate(cases):
        slots = list(calendar(c))
        clock = "/".join(f"{x}.{y}" for x, y in slots)
        cid = schedules.setdefault(clock, len(schedules))
        metadata.append((index, *c, cid))
        paths, edit = contrasts(c)
        base = paths["now"]
        for p in POLICIES:
            trial = paths[p]
            code = compact(trial)
            trace = lines.setdefault(code, len(lines))
            values = grade(base, trial)
            results.append((index, p, trace, *values))
            stats = dict(zip(METRICS, values))
            stats.update(n=1, jobs=2 * len(slots))
            row = {k: stats[k] for k in SUM}
            for factor in ("all", "offset", "fixed", "order", "clash", "tail"):
                level = "*" if factor == "all" else str(getattr(c, factor))
                counts[c.warm, c.reset, p, factor, level].update(row)
        if edit is None:
            require(paths["splice"] == paths["three"], "spurious splice")
            forks.append((index, *("",) * 10))
        else:
            s, prev = edit
            n = prev + 1
            main, alt = paths["three"], paths["splice"]
            record = main[s][prev]
            earliest = min(f - sub for _, sub, f in main[s][:prev])
            require(all(x[:n] == y[:n] for x, y in zip(main, alt)), "splice changed actual past")
            old, new = main[s][n], alt[s][n]
            forks.append((index, "AB"[s], n, old[0], record[2] - record[1], earliest,
                          old[1] - old[0], new[1] - new[0], new[2] - old[2],
                          alt[1 - s][n][2] - main[1 - s][n][2],
                          sum(metrics(r)[0] for r in alt) - sum(metrics(r)[0] for r in main)))
    names = ["warm", "reset", "policy", "factor", "level"]
    out = {
        "cases": table(["id", *Site._fields, "calendar"], metadata),
        "arrivals": table(["calendar", "arrivalA_arrivalB"], enumerate(schedules)),
        "traces": table(["trace", "outsideA_queueA_outsideB_queueB"], enumerate(lines)),
        "runs": table(["id", "policy", "trace", *METRICS], results),
        "summary": table([*names, *SUM],
                         ((*k, *(row[m] for m in SUM)) for k, row in sorted(counts.items()))),
        "splice": table(("id side round tick previous_elapsed replacement old_wait new_wait "
                         "own_delta other_delta total_delta").split(), forks),
    }
    return {prefix + "_" + key + ".csv": text for key, text in out.items()}
