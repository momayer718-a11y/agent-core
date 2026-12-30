"""A local exception to learned timing, without a preset sign for the change."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path

from earlier import compare, metrics

HERE = Path(__file__).resolve().parent
SIZES = {"dev": (2, 3), "hold": (4, 6)}
WORLDS = ("stay", "gone", "plain", "empty", "broken")
RULES = ("learn", "keep", "now", "mixed", "forget")


def machine(a, b, w, share):
    x = a + w
    y = b
    if x == y:
        return [[a, w, x, x + 4, x + 6], [b, 0, y, y + 2, y + 4]]
    return [
        [a, w, x, x, x + 2 - int(share and x - y == 1)],
        [b, 0, y, y, y + 2 - int(share and y - x == 1)],
    ]


class Routine:
    def __init__(self, rule):
        self.rule = rule
        self.table = {}
        self.wait = 0
        self.ref = None
        self.step = 0
        self.origin = None
        self.count = 0

    def position(self, arrival):
        if self.origin is None or self.rule == "mixed":
            return 0
        return arrival - self.origin - self.count * self.step

    def receive(self, arrival, lag):
        if self.origin is None:
            self.origin = arrival
            self.ref = lag
        if self.count == 1:
            self.step = arrival - self.origin
        key = self.position(arrival)
        self.count += 1
        if self.rule == "now":
            return
        if lag > 2 * self.ref:
            self.wait = self.ref
            self.table.clear()
        elif self.wait and self.rule not in ("keep", "forget"):
            history = self.table.setdefault(key, set())
            if history and lag not in history:
                self.wait = 0
                self.table.clear()
            else:
                history.add(lag)


def play(bits, p, world, rule):
    local = Routine(rule)
    rows = []
    for i, early in enumerate((0,) * 12 + bits + (0,)):
        j = i >= 12 + p
        shifted = world in ("gone", "empty") and j
        sharing = world not in ("plain", "empty") and not (world == "broken" and j)
        t = 12 * (i + 1)
        pair = machine(t - early, t + 5 * (i < 6 or shifted), local.wait, sharing)
        a, w, s, _, f = pair[0]
        local.receive(a, f - s)
        assert not rows or max(v[4] for v in rows[-1]) <= min(t - early, pair[1][0])
        rows.append(pair)
    return rows


def recall(log, i, rule, omit=False, erase=False, other=None):
    local = Routine(rule)
    for row in log[:i]:
        a, _, s, _, d = row[0]
        local.receive(a, d - s)
    if omit:
        return local.wait
    a, _, s, _, d = log[i][0]
    if erase:
        local.table.pop(local.position(a), None)
    if other is not None:
        r = other[i][0]
        d = s + r[4] - r[2]
    local.receive(a, d - s)
    return local.wait


def classify(bits, p, rule, pair, kept, shared):
    stay, gone = pair
    begin = 12 + p
    seen = bits[p:]
    off = any(not r[0][1] for r in stay[7:begin])
    out = dict(
        premature=int(off), false_stop=int(any(not r[0][1] for r in stay[7:])), days=1
    )
    if not any(seen):
        return dict(out, reason="no_early")
    i = begin + seen.index(1)
    paid = []
    for r in (stay[i], gone[i]):
        ordinary = machine(r[0][0] + 1, r[1][0], r[0][1], shared)
        paid.extend(
            u[4] - u[0] - (v[4] - v[0]) for u, v in zip(r, ordinary, strict=True)
        )
    out["early_cost"] = int(max(paid) > 0)
    out["early_saving"] = int(min(paid) < 0)
    if any(v[: i + 1] != k[: i + 1] for v, k in zip(pair, kept, strict=True)):
        return dict(out, reason="changed_before")
    if (
        [r[0] for r in stay[:i]] != [r[0] for r in gone[:i]]
        or stay[i][0][:3] != gone[i][0][:3]
        or stay[i][0][4] == gone[i][0][4]
    ):
        return dict(out, reason="no_evidence")
    action = [r[i + 1][0][1] for r in pair]
    if action != [2, 0]:
        return dict(out, reason="no_split")
    flip = [recall(r, i, rule, other=pair[1 - j]) for j, r in enumerate(pair)]
    masked = [recall(r, i, rule, omit=True) for r in pair]
    history = [recall(r, i, rule, erase=True) for r in pair]
    if flip != action[::-1] or masked != [2, 2] or history != [2, 2]:
        return dict(out, reason="not_specific")
    totals = compare(kept[1], gone)
    if (
        stay != kept[0]
        or any(r[0][1] for r in gone[i + 1 :])
        or any(totals[k] for k in ("harmed", "a_slower", "b_slower"))
        or totals["a_saved_time"] <= 0
    ):
        return dict(out, reason="not_safe")
    if out["early_cost"]:
        return dict(out, reason="early_hurt")
    return dict(out, reason="passed")


def collect(sample):
    p, q = SIZES[sample]
    tallies = {x: {r: Counter() for r in RULES} for x in ("warm", "plain")}
    billing = {x: {r: Counter() for r in RULES} for x in WORLDS}
    counter = Counter()
    trace = sha256()
    examples = {}
    for bits in product((0, 1), repeat=p + q):
        rows = {(x, r): play(bits, p, x, r) for x in WORLDS for r in RULES}
        for (x, r), job in rows.items():
            trace.update(json.dumps(job, separators=(",", ":")).encode())
            ref = rows[x, "keep"]
            recent = slice(8 + p, 12 + p)
            assert all(pair[0][1] for pair in ref[recent])
            billing[x][r].update(compare(ref, job))
        for tag, left, right in (("warm", "stay", "gone"), ("plain", "plain", "empty")):
            kept = [rows[left, "keep"], rows[right, "keep"]]
            for rule in RULES:
                pair = [rows[left, rule], rows[right, rule]]
                rec = classify(bits, p, rule, pair, kept, tag == "warm")
                why = rec.pop("reason")
                qualified = compare(rows[left, "now"][recent], kept[0][recent])["joint"]
                rec["eligible"] = qualified
                rec["operational"] = int(why == "passed")
                if not qualified:
                    why = "not_previously_useful"
                tallies[tag][rule].update(rec)
                tallies[tag][rule][why] += 1
                if tag == "warm" and rule == "learn":
                    examples.setdefault(why, list(bits))
                    if why == "passed":
                        j = 12 + p + bits[p:].index(1)
                        bad = rows["broken", "learn"]
                        good = rows["gone", "learn"]
                        assert [r[0] for r in bad[: j + 1]] == [
                            r[0] for r in good[: j + 1]
                        ]
                        assert bad[j + 1][0][:3] == good[j + 1][0][:3]
                        counter["identical"] += 1
                        collision = compare(
                            [rows["broken", "keep"][j + 1]], [bad[j + 1]]
                        )
                        counter["next_hurt"] += collision["harmed"]
                        if collision["harmed"] and "counterexample" not in examples:
                            examples["counterexample"] = {
                                "calendar": bits,
                                "at": j + 1,
                                "trace": {
                                    x: rows[x, "learn"][j : j + 2]
                                    for x in ("stay", "gone", "broken")
                                },
                                "cost": {
                                    x: [metrics(rows[x, r]) for r in ("keep", "learn")]
                                    for x in ("stay", "gone", "broken")
                                },
                            }
    for mode in tallies.values():
        for rec in mode.values():
            for k in (
                "passed",
                "early_cost",
                "early_saving",
                "false_stop",
                "premature",
            ):
                rec.setdefault(k, 0)
    main = tallies["warm"]["learn"]
    tests = {
        "rate": 4 * main["passed"] >= 3 * main["days"],
        "stable": not main["false_stop"],
        "plain": not any(v["passed"] for v in tallies["plain"].values()),
        "forget": not tallies["warm"]["forget"]["passed"],
        "mixed": tallies["warm"]["mixed"]["premature"] > 0,
        "broken": counter["next_hurt"] > 0,
    }
    return {
        "p": p,
        "q": q,
        "counts": tallies,
        "tests": tests,
        "passed": all(tests.values()),
        "counter": counter,
        "cases": examples,
        "costs": billing,
        "digest": trace.hexdigest(),
    }


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("sample", choices=SIZES)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    result = collect(args.sample)
    if args.check:
        assert json.loads(json.dumps(result)) == json.loads(
            (HERE / f"warm_{args.sample}.json").read_bytes()
        )
        print("All paired starts, memory changes and costs agree.")
    else:
        print(json.dumps(result, sort_keys=True, indent=2))
