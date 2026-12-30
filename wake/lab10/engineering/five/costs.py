"""Observers run only on completed traces. Time is charged from arrival."""

from collections import defaultdict
from itertools import product

from jobtime import measure


METRICS = ("joint", "safe", "hurt", "one", "hidden", "trade", "net")


def score(before, after, slower):
    good = bad = 0
    net = 0
    for (total, high, late), (new, peak, overdue) in zip(before, after):
        good += new < total and peak <= high and overdue <= late
        bad += new > total or peak > high or overdue > late
        net += total - new
    return (int(good == 2), int(good == 2 and not slower), int(bad > 0),
            int(good == 1), int(net > 0 and bad > 0), int(net == 0 and slower), net)


def account(scene, trace):
    jobs, times = {}, {}
    for p, dates in enumerate(scene.arrivals):
        for i, at in enumerate(dates):
            key = f"{p}.{i}"
            begin = trace.starts[p][i]
            jobs[key] = [str(p), at, 1, 3]
            times[key] = [at + trace.waits[p][i], begin, begin + 1]
    receipt = measure(jobs, times)
    return tuple(tuple(g[k] for k in ("total", "worst", "late"))
                 for g in receipt["by_side"].values()), receipt["end"]


def mask(indices):
    return "x" + format(sum(1 << i for i in indices), "x")


def word(data):
    return "x" + bytes(data).hex()


def event(seq):
    return min(seq, default="")


def facts(scene, raw, ref, base_stats):
    stats, end = account(scene, raw)
    row = {"case": scene.key, "collide": mask(raw.collisions),
           "block": mask(raw.blocked), "closed": len(raw.blocked), "end": end,
           "idle": end - len(raw.blocked) - sum(map(len, raw.starts))}
    new, lost, waits = [], [], []
    for p, side in enumerate("ab"):
        total, worst, late = stats[p]
        outside, service = sum(raw.waits[p]), len(raw.starts[p])
        changes = []
        for j, (x, y) in enumerate(zip(ref.starts[p], raw.starts[p])):
            if x > y:
                new.append(y + 1)
                changes.append("f")
            elif x < y:
                lost.append(x + 1)
                changes.append("s")
            else:
                changes.append(".")
            if raw.waits[p][j]:
                waits.append(scene.arrivals[p][j])
        data = {"wait": "w" + "".join(map(str, raw.waits[p])),
                "start": word(raw.starts[p]), "delta": "".join(changes),
                "outside": outside, "queue": total - outside - service,
                "service": service, "total": total, "worst": worst, "late": late}
        row.update({k + "_" + side: v for k, v in data.items()})
    row.update(first=event(waits), gain=event(new), loss=event(lost))
    row.update(zip(METRICS, score(base_stats, stats, bool(lost))))
    return row, stats


def schedules(dates, moves, side, phase):
    """Build all rotated admission lists. Repeated lists retain all their indices."""
    variants = defaultdict(list)
    a = moves[1:]
    for i in range(len(a)):
        variants[(0,) + a[i:] + a[:i]].append(i)
    result = []
    for waits, offsets in variants.items():
        entries = []
        for t, w in zip(dates, waits):
            at = t + w
            entries.append((at, (side + phase + at) % 2, side, t))
        result.append((entries, offsets))
    return result


def charge(entries, gate, ref, stats):
    """Fast path for a fixed submission schedule. Compute unavailable slots first."""
    entries.sort()
    unavailable = set()
    if gate != "rigid":
        prior, last = -1, -10
        for now, _, _, _ in entries:
            if now == prior:
                unavailable.add(now)
                if gate == "memory" and now - last <= 5:
                    unavailable.add(now + 1)
                last = now
            prior = now
    next_free = 0
    idx, totals, high, late = [0, 0], [0, 0], [0, 0], [0, 0]
    slower = False
    for now, _, p, t in entries:
        if now > next_free:
            next_free = now
        while next_free in unavailable:
            next_free += 1
        if next_free > ref.starts[p][idx[p]]:
            slower = True
        idx[p] += 1
        next_free += 1
        duration = next_free - t
        totals[p] += duration
        if duration > high[p]:
            high[p] = duration
        late[p] += duration > 3
    return score(stats, zip(totals, high, late), slower)


def rotate(scene, trial, ref, stats):
    opts = [schedules(scene.arrivals[p], trial.waits[p], p, scene.phase) for p in (0, 1)]
    span = len(trial.waits[0]) - 1
    bits = [0] * (len(METRICS) - 1)
    n = net = 0
    bounds = []
    for (left, xs), (right, ys) in product(*opts):
        results = charge(left + right, scene.gate, ref, stats)
        offsets = sum(1 << (x * span + y) for x in xs for y in ys)
        n += offsets.bit_count()
        for i, positive in enumerate(results[:-1]):
            if positive:
                bits[i] |= offsets
        net += results[-1] * len(xs) * len(ys)
        bounds.append(results[-1])
    if n != span ** 2:
        raise ArithmeticError("missing budget matches")
    row = {"case": scene.key, "n": n, "unique": len(bounds), "min_net": min(bounds),
           "max_net": max(bounds), "net": net}
    for name, flags in zip(METRICS, bits):
        row[name] = flags.bit_count()
        row[name + "_bits"] = "x" + format(flags, "x")
    return row
