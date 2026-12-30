"""Receipts from both actions can restrict which columns travel together."""

import argparse
import hashlib
import json
from collections import Counter
from functools import lru_cache
from pathlib import Path
from random import Random

from columns import MASKS, PAIRS, bill, code, machine, select

HERE = Path(__file__).resolve().parent
RANGES = {"dev": (1301, 1312), "hold": (82001, 83024)}
RULES = ("both", "short", "minimal", "exact", "stop", "rotate")


def jobs(seed):
    rng = Random(seed)
    ij = rng.choice(PAIRS)
    values = [[4] * 5 for _ in range(8)]
    for _ in range(24):
        x = [rng.choice((2, 4)) for _ in range(5)]
        y, k = x.copy(), rng.randrange(6)
        if k:
            y[k - 1] = 6 - y[k - 1]
        values.extend((x, y))
    return ij, values


@lru_cache(maxsize=16384)
def shortest(edges):
    out = []
    for m in MASKS:
        if out and out[0].bit_count() < m.bit_count():
            break
        if all(m & d for d in edges):
            out.append(m)
    return tuple(out)


def choose(x, old, fresh, w, rule):
    if rule in ("short", "minimal", "exact", "stop"):
        if rule in ("exact", "stop") and any(
            (rule == "stop" or y == x) and t > 2 * w for y, t in fresh
        ):
            return w
        return select(x, old, w, rule)
    if rule == "rotate":
        fresh = [(y, fresh[i - 1][1]) for i, (y, _) in enumerate(fresh)]

    def read(rows):
        yes, no = set(), set()
        for y, t in rows:
            (yes if t > 2 * w else no).add(y)
        return yes, {p ^ q for p in yes for q in no}

    slow, a = read(old)
    blocked, b = read(fresh)
    subset = shortest(frozenset(a | b))
    if subset and all(
        any(not ((x ^ y) & m) for y in slow)
        and not any(not ((x ^ y) & m) for y in blocked)
        for m in subset
    ):
        return 0
    return w


def run(ij, tasks, rule):
    old, fresh, out = [], [], []
    w = floor = first = None
    trial_day = rule == "both"
    c = Counter(days=1)
    samples = {}
    errors = []
    gain = []
    for j, v in enumerate(tasks):
        x = code(v)
        a = max(max(v), sum(v[i] for i in ij))
        b = 8 if j else 16
        act = choose(x, old, fresh, w, rule) if w else 0
        r = machine(a, act, b)
        t = r[4] - r[2]
        out.append(r)
        floor = min(floor, t) if floor else t
        if w is None:
            if t > 2 * floor:
                w = floor
            continue
        if j >= 8:
            c["opportunities"] += a == 6
            if not act:
                c["moves"] += 1
                if a == 6:
                    gain.append(j)
                if a == 8:
                    errors.append(j)
            elif a == 6:
                c["missed"] += 1
            if (
                trial_day
                and first is not None
                and act
                and a == 8
                and v not in tasks[:j]
            ):
                alternative = choose(
                    x, old, fresh[:first] + fresh[first + 1 :], w, rule
                )
                if not alternative:
                    c["actual_blocks"] += 1
                    samples.setdefault(
                        "saved",
                        dict(
                            at=j + 1,
                            source=errors[0] + 1,
                            values=v,
                            without=alternative,
                            with_receipt=act,
                        ),
                    )
        if act:
            old.append((x, t))
        else:
            fresh.append((x, t))
            if trial_day and t > 2 * w and first is None:
                first = len(fresh) - 1
                samples["failure"] = dict(at=j + 1, values=v, row=r)
                seen = set(map(code, tasks[: j + 1]))
                mark = []
                for u in range(32):
                    without = choose(u, old, fresh[:-1], w, rule)
                    after = choose(u, old, fresh, w, rule)
                    style = "same" if u == x else "seen" if u in seen else "novel"
                    result = ("extra", "joint", "harm")[sum((u >> i) & 1 for i in ij)]
                    kind = "closed" if after else "opened"
                    if without != after:
                        c[style + "_" + kind + "_" + result] += 1
                        mark.append([u, without, after])
                    if after and result == "harm" and style == "novel" and not without:
                        c["novel_day"] = 1
                    if without == 0 and u == x:
                        c["exact_closed_harm"] += 1
                    c["forks"] += 1
                samples["failure"]["edits"] = mark
    c["joint"] = len(gain)
    c["none"] = int(not c["opportunities"])
    c["first"] = int(bool(errors))
    c["errors"] = len(errors)
    c["again"] = len(errors) - c["first"]
    if "saved" in samples:
        later = next((j + 1 for j in gain if j + 1 > samples["saved"]["at"]), None)
        samples["saved"]["later"] = later
        if later:
            c["recovered"] = 1
            samples["recovered"] = samples["saved"]
    return out, c, samples


def collect(phase):
    lo, hi = RANGES[phase]
    costs = {r: Counter() for r in RULES}
    counts = {r: Counter() for r in RULES}
    examples = {}
    hashes = []
    for seed in range(lo, hi + 1):
        ij, tasks = jobs(seed)
        base = [
            machine(
                max(max(v), sum(v[k] for k in ij)), 2 if j >= 2 else 0, 8 if j else 16
            )
            for j, v in enumerate(tasks)
        ]
        runs = {}
        for rule in RULES:
            rows, c, s = run(ij, tasks, rule)
            runs[rule] = rows
            counts[rule].update(c)
            costs[rule].update(bill(base, rows))
            if rule == "both":
                for name, sample in s.items():
                    examples.setdefault(
                        name, dict(seed=seed, serial=[i + 1 for i in ij], **sample)
                    )
        data = json.dumps(
            [ij, tasks, runs], sort_keys=True, separators=(",", ":")
        ).encode()
        hashes.append(hashlib.sha256(data).hexdigest())
    m, n = counts["both"], counts["short"]
    tests = dict(
        repeat=bool(n["again"] and 2 * m["again"] <= n["again"]),
        gain=10 * m["joint"] >= 9 * n["joint"],
        loss=m["errors"] < n["errors"],
        protection=32 * m["novel_day"] >= m["days"],
        actual=64 * m["recovered"] >= m["days"],
    )
    return dict(
        first=lo,
        last=hi,
        counts=counts,
        costs=costs,
        tests=tests,
        passed=all(tests.values()),
        examples=examples,
        hashes=hashes,
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable assertions")
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=RANGES)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    result = collect(a.phase)
    if a.check:
        assert result == json.loads(
            (HERE / f"both_{a.phase}.json").read_text(encoding="utf8")
        )
        print("both", a.phase, "replayed")
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True))
