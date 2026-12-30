"""Event-by-event validation with an independent queue and signed contact scores."""

import json
import sys
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from random import Random

from columns_check import priced

NAMES = "raw shaft gap both lag habit direct offset".split()
PAIRS = list(map(lambda v: divmod(v, 8), range(64)))


@lru_cache(maxsize=None)
def queue(t, c, w):
    h = t + w
    busy = c
    pending = []
    first = {}
    for clock in range(32):
        if clock == 8:
            pending.append("b")
        if clock == h:
            if clock == 8:
                pending.append("clean")
            pending.append("a")
        if not busy and pending:
            if pending == ["b", "clean", "a"]:
                pending[0], pending[1] = "clean", "b"
            first[pending.pop(0)] = clock
            busy = 2
        if busy:
            busy -= 1
    return (t, w, h, first["a"], first["a"] + 2, 8, first["b"], first["b"] + 2, c)


@lru_cache(maxsize=None)
def outcome(t, c, w):
    r, s = queue(t, c, w), queue(t, c, 2 - w)
    left = r[4] - s[4]
    right = r[7] - s[7]
    if left * right < 0:
        return "split"
    if left > 0 or right > 0:
        return "error"
    if left < 0 and right < 0:
        return "both"
    if left < 0 or right < 0:
        return "one"
    return "tie"


def replay(pairs, jobs, other, method, source):
    left = [0] * 8
    right = [0] * 8
    common = 0

    def turn(i, j):
        return 2 if left[i] + right[j] + common > 2 else 0

    rows = []
    for h, (i, j) in enumerate(jobs):
        w = turn(i, j)
        if method == "habit":
            w = 2 if h else 0
        if method == "direct":
            w = 0
        if method == "offset":
            w = source[h if h < 8 else h - 1 if (h - 8) % 64 else h + 63][1]
        t = pairs[i, j]
        c = other[h]
        row = queue(t, c, w)
        limit = 2 if h and method in ("both", "lag", "gap") else 0
        pressed = 0
        for tick in range(row[2], row[3]):
            if method in ("shaft", "both") and tick < c:
                continue
            if method == "lag" and h and tick < other[h - 1]:
                continue
            if method == "habit" and h >= 8 or method in ("direct", "offset"):
                continue
            if limit:
                limit -= 1
            else:
                pressed += 1
        inc = pressed if not w else -pressed
        left[i] += inc
        right[j] += inc
        common += inc
        rows.append(row + (pressed,))
    terminal = sum(
        outcome(t, c, turn(i, j)) == "error"
        for (i, j), t in pairs.items()
        for c in range(2, 15, 4)
    )
    return rows, terminal


def price(base, rows):
    result = Counter(priced(base, rows))
    c = [v[8] for v in rows]
    result.update(
        c_total=sum(c),
        c_worst=max(c),
        c_late=sum(x >= 11 for x in c),
        c_saved_total=0,
        c_slower=0,
    )
    for row in rows:
        t, w, x, a, _, _, _, _, release, p = row
        tag = outcome(t, release, w)
        result[tag] += 1
        result["marked"] += bool(p)
        result["nonerror_mark"] += bool(p and tag != "error" and tag != "split")
        result["unmarked_error"] += bool(not p and tag == "error")
        result["pressure"] += p
        result["prior_wait"] += max(release - x, 0)
        result["clear_wait"] += 2 if x == 8 else 0
        result["other_wait"] += (
            max(0, max(8, release) + 2 - max(x, release)) if x >= 8 else 0
        )
    return result


def check(path):
    doc = json.loads(Path(path).read_text())
    a, b = doc["first"], doc["last"]
    assert (a, b) in {(3501, 3512), (85001, 85512)}
    assert len(doc["hashes"]) == b - a + 1
    counts = {m: Counter() for m in NAMES}
    all_cost = {m: Counter() for m in NAMES}
    late = {m: Counter() for m in NAMES}
    witnesses = {}
    for seed in range(a, b + 1):
        rng = Random(seed)
        x = rng.sample(range(8), 4)
        y = rng.sample(range(8), 4)
        lengths = {(i, j): 4 + 2 * (i in x) + 2 * (j in y) for i, j in PAIRS}
        jobs = [(x[rng.randrange(4)], y[rng.randrange(4)]) for _ in range(8)]
        for _ in range(8):
            block = PAIRS[:]
            rng.shuffle(block)
            jobs.extend(block)
        other = [2] * 8 + [2 + 4 * rng.randrange(4) for _ in range(512)]
        base = [
            queue(lengths[j], c, 2 if h else 0)
            for h, (j, c) in enumerate(zip(jobs, other))
        ]
        source = None
        digest = sha256()
        for m in NAMES:
            rows, end = replay(lengths, jobs, other, m, source)
            digest.update(b"".join(map(bytes, rows)))
            if m == "raw":
                source = rows
                for h, rec in enumerate(rows[264:], 264):
                    if not rec[9]:
                        continue
                    label = outcome(rec[0], rec[8], rec[1])
                    if label in ("tie", "split"):
                        continue
                    name = "bad" if label == "error" else "useful"
                    if name not in witnesses:
                        witnesses[name] = dict(
                            seed=seed,
                            at=h + 1,
                            item=list(jobs[h]),
                            row=list(rec),
                            alternative=list(queue(rec[0], rec[8], 2 - rec[1])),
                        )
            full = price(base, rows)
            part = price(base[264:], rows[264:])
            all_cost[m].update(full)
            late[m].update(part)
            stats = counts[m]
            stats.update(
                days=1,
                errors_late=int(part["error"] > 0),
                nonerror_late=int(part["nonerror_mark"] > 0),
                counter=int(min(part["error"], part["nonerror_mark"]) > 0),
            )
            if m not in ("direct", "habit", "offset"):
                good = [outcome(r[0], r[8], r[1]) for r in rows]
                warm = all(
                    r[1] == 2 and g == "both" for r, g in zip(rows[4:8], good[4:8])
                )
                ok = "error" not in good[456:]
                later = {}
                hits = []
                for h in range(519, 7, -1):
                    j = later.get(jobs[h])
                    if (
                        j
                        and not rows[j][1]
                        and not rows[h][1]
                        and good[h] == "both"
                        and all(
                            rows[k][1] and good[k] in ("both", "one")
                            for k in (h - 1, h + 1)
                        )
                    ):
                        hits.append((h, j))
                    later[jobs[h]] = h
                if m == "both" and hits:
                    h, j = hits[-1]
                    witnesses.setdefault(
                        "repeat",
                        dict(
                            seed=seed,
                            at=h + 1,
                            following=j + 1,
                            triplet=list(map(list, rows[h - 1 : h + 2])),
                            next=list(rows[j]),
                        ),
                    )
                stats.update(
                    habit=warm,
                    last_clean=ok,
                    terminal_errors=end,
                    perfect=end == 0,
                    repeat=bool(hits),
                    passed=int(
                        bool(hits and warm and ok and end == 0 and full["joint"])
                    ),
                )
        assert digest.hexdigest() == doc["hashes"][seed - a], seed
    assert witnesses == doc["cases"]
    assert all_cost == doc["costs"] and late == doc["late"]
    assert counts == doc["counts"]
    goal = 3 * (b - a + 1) / 4
    tests = dict(
        counter=counts["raw"]["counter"] >= goal,
        reduce=late["both"]["error"] <= late["raw"]["error"] / 2,
        strict=all_cost["raw"]["error"] > all_cost["both"]["error"],
        passed=counts["both"]["passed"] >= goal,
    )
    assert tests == doc["tests"] and doc["passed"] == all(tests.values())
    print("queue, moving parts and all alternative arrival checks", a, b)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) < 2:
        raise SystemExit("require checks enabled and paths")
    for p in sys.argv[1:]:
        check(p)
