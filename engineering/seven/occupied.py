"""An independent job can hold the station while the chosen path is sensible."""

import argparse
import json
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from random import Random

from columns import bill
from pressure import ITEMS, load, path, prep

HERE = Path(__file__).resolve().parent
RANGES = {"dev": (3501, 3512), "hold": (85001, 85512)}
METHODS = ("raw", "shaft", "gap", "both", "lag", "habit", "direct", "offset")
RELEASES = (2, 6, 10, 14)


def supply(seed):
    rng = Random(seed)
    slow = [rng.sample(range(8), 4) for _ in range(2)]
    jobs = [tuple(rng.choice(p) for p in slow) for _ in range(8)]
    for _ in range(8):
        batch = ITEMS.copy()
        rng.shuffle(batch)
        jobs += batch
    free = [2] * 8 + [rng.choice(RELEASES) for _ in range(512)]
    return slow, jobs, free


@lru_cache(maxsize=None)
def service(t, c, w):
    x = t + w
    if x < 8:
        a = max(c, x)
        b = max(8, a + 2)
    else:
        b = max(8, c) + 2 * (x == 8)
        a = max(x, b + 2)
    return (t, w, x, a, a + 2, 8, b, b + 2, c)


@lru_cache(maxsize=None)
def evaluate(t, c, w):
    r, s = (service(t, c, v) for v in (w, 2 - w))
    dif = [r[i] - s[i] for i in (4, 7)]
    if not any(dif):
        return "tie"
    if min(dif) >= 0:
        return "error"
    if max(dif) <= 0:
        return "both" if max(dif) < 0 else "one"
    return "split"


def play(length, jobs, free, method, forced=None):
    press = [[0] * 17 for _ in range(2)]
    rows = []
    previous = stroke = 0
    for k, (job, c) in enumerate(zip(jobs, free, strict=True)):
        if forced is not None:
            w = forced[k]
        elif method == "direct":
            w = 0
        elif method == "habit" and k >= 8:
            w = 2
        else:
            w = path(press, job)
        r = service(length[job], c, w)
        engage = (
            c if method in ("shaft", "both") else previous if method == "lag" else 0
        )
        slack = stroke if method in ("gap", "both", "lag") else 0
        mark = max(0, r[3] - max(engage, r[2]) - slack)
        if method in ("direct", "offset") or (method == "habit" and k >= 8):
            mark = 0
        if mark:
            load(press, job, w, mark, "local")
        rows.append((*r, mark))
        previous = c
        stroke = r[4] - r[3]
    terminal = None
    if method not in ("habit", "direct", "offset"):
        terminal = sum(
            evaluate(length[x], c, path(press, x)) == "error"
            for x in ITEMS
            for c in RELEASES
        )
    return rows, terminal


def classify(rows):
    c = Counter()
    for t, w, x, a, _, _, _, _, release, p in rows:
        which = evaluate(t, release, w)
        c[which] += 1
        c["marked"] += int(p > 0)
        c["nonerror_mark"] += bool(p and which in ("tie", "both", "one"))
        c["unmarked_error"] += int(not p and which == "error")
        c["pressure"] += p
        c["prior_wait"] += max(0, release - x)
        c["clear_wait"] += 2 * (x == 8)
        c["other_wait"] += a - max(x, release) - 2 * (x == 8)
    return c


def totals(base, run):
    c = bill(base, run)
    c.update(
        c_total=sum(x[8] for x in run),
        c_worst=max(x[8] for x in run),
        c_late=sum(x[8] > 10 for x in run),
        c_slower=sum(x[8] > y[8] for x, y in zip(run, base, strict=True)),
        c_saved_total=sum(y[8] - x[8] for x, y in zip(run, base, strict=True)),
    )
    return c


def collect(phase):
    low, high = RANGES[phase]
    totals_by = {m: Counter() for m in METHODS}
    later = {m: Counter() for m in METHODS}
    counts = {m: Counter() for m in METHODS}
    hashes = []
    samples = {}
    for seed in range(low, high + 1):
        slow, jobs, free = supply(seed)
        times = {x: prep(slow, x) for x in ITEMS}
        runs = {m: play(times, jobs, free, m) for m in METHODS[:-1]}
        raw = runs["raw"][0]
        order = [row[1] for row in raw]
        shifted = order[:8] + [
            order[k - 1 if (k - 8) % 64 else k + 63] for k in range(8, 520)
        ]
        runs["offset"] = play(times, jobs, free, "offset", shifted)
        base = runs["habit"][0]
        for name, (rows, n) in runs.items():
            stats = counts[name]
            s = classify(rows)
            e = classify(rows[-256:])
            price = totals(base, rows)
            tail = totals(base[-256:], rows[-256:])
            totals_by[name].update(s)
            totals_by[name].update(price)
            later[name].update(e)
            later[name].update(tail)
            stats["days"] += 1
            stats["errors_late"] += bool(e["error"])
            stats["nonerror_late"] += bool(e["nonerror_mark"])
            stats["counter"] += bool(e["error"] and e["nonerror_mark"])
            if n is not None:
                old = [
                    x[1] == 2 and evaluate(x[0], x[8], 2) in ("both", "one")
                    for x in rows
                ]
                now = [x[1] == 0 and evaluate(x[0], x[8], 0) == "both" for x in rows]
                repeated = []
                for k in range(8, 519):
                    if not (old[k - 1] and now[k] and old[k + 1]):
                        continue
                    if jobs[k] not in jobs[k + 1 :]:
                        continue
                    j = jobs.index(jobs[k], k + 1)
                    if rows[j][1] == 0:
                        repeated.append((k, j))
                warm = all(old[4:8]) and all(
                    evaluate(x[0], x[8], x[1]) == "both" for x in rows[4:8]
                )
                final = not classify(rows[-64:])["error"]
                stats["last_clean"] += final
                stats["terminal_errors"] += n
                stats["perfect"] += n == 0
                stats["habit"] += warm
                stats["repeat"] += bool(repeated)
                stats["passed"] += bool(
                    warm
                    and repeated
                    and price["joint"]
                    and not price["c_slower"]
                    and final
                    and not n
                )
                if name == "both" and repeated:
                    k, j = repeated[0]
                    samples.setdefault(
                        "repeat",
                        dict(
                            seed=seed,
                            at=k + 1,
                            following=j + 1,
                            triplet=rows[k - 1 : k + 2],
                            next=rows[j],
                        ),
                    )
            if name == "raw":
                for label in ("bad", "useful"):
                    k = next(
                        (
                            i
                            for i, v in enumerate(rows)
                            if i >= 264
                            and v[9]
                            and (
                                (
                                    label == "bad"
                                    and evaluate(v[0], v[8], v[1]) == "error"
                                )
                                or (
                                    label == "useful"
                                    and evaluate(v[0], v[8], v[1]) in ("both", "one")
                                )
                            )
                        ),
                        None,
                    )
                    if k is not None:
                        v = rows[k]
                        samples.setdefault(
                            label,
                            dict(
                                seed=seed,
                                at=k + 1,
                                item=jobs[k],
                                row=v,
                                alternative=service(v[0], v[8], 2 - v[1]),
                            ),
                        )
        hashes.append(
            sha256(bytes(u for m in METHODS for v in runs[m][0] for u in v)).hexdigest()
        )
    days = high - low + 1
    tests = {
        "counter": 4 * counts["raw"]["counter"] >= 3 * days,
        "reduce": 2 * later["both"]["error"] <= later["raw"]["error"],
        "strict": totals_by["both"]["error"] < totals_by["raw"]["error"],
        "passed": 4 * counts["both"]["passed"] >= 3 * days,
    }
    return dict(
        first=low,
        last=high,
        counts=counts,
        costs=totals_by,
        late=later,
        cases=samples,
        tests=tests,
        passed=all(tests.values()),
        hashes=hashes,
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable checks")
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=RANGES)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    data = json.dumps(collect(a.phase), indent=2, sort_keys=True)
    if a.check:
        assert json.loads(data) == json.loads(
            (HERE / f"occupied_{a.phase}.json").read_text(encoding="utf8")
        )
        print("occupied", a.phase, "replayed")
    else:
        print(data)
