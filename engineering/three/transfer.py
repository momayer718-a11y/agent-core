"""Second test. Frozen first reader plus the release condition learned from normal turns."""

import json
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

from corework.returning import ReturnGuard

from study import criteria, observed, readings, tally, train
from worlds import CONDITIONS, FAMILIES, SIZE, Machine, reference, rng

FRESH = range(28101, 28229)
STRESS = ("late", "unsteady", "irregular")
METHODS = ("base", "one_tick", "one_use", "return", "forever")


def combine(now, before):
    return {k: "hold" if v == "pass" and k in before else v for k, v in now.items()}


def play(family, seed, arm, base, answers, ref, renamed=False):
    enhanced = ReturnGuard(ref)
    outcomes = []
    marks = {k: [] for k in METHODS}
    last_use, prior, ever = set(), set(), set()
    world = Machine(family, seed, renamed=renamed)
    shift = rng(seed, "unordered")
    readings_now = world.panel()
    prior_feed = []
    for i in range(SIZE):
        delayed = arm == "late" and i % 5 == 2
        feed = readings(readings_now, i, 2 if delayed else 0)
        if delayed:
            feed = prior_feed + feed
        prior_feed = feed
        now = observed(base.scan(feed, i + 1))
        pending = observed(enhanced.scan(feed, i + 1))
        assert all(
            pending[k] == v or (v == "pass" and pending[k] == "hold")
            for k, v in now.items()
        )
        holds = {q for q, v in now.items() if v == "hold"}
        marks["base"].append(now)
        marks["return"].append(pending)
        marks["one_tick"].append(combine(now, prior))
        marks["one_use"].append(combine(now, last_use))
        marks["forever"].append(combine(now, ever))
        ever |= holds
        prior = holds
        # Only now do we draw the next unit of work. In the stress arms
        # replace the alternating phase with independent fair coin flips.
        station = world.schedule.randrange(4)
        if arm in ("unsteady", "irregular"):
            world.n[station] = shift.randrange(2)
        condition = {"unsteady": "steady", "irregular": "wear", "late": "wear"}.get(
            arm, arm
        )
        q, y, readings_now = world.draw(station, condition)
        outcomes.append((q, answers[q], y))
        last_use.discard(q)
        if q in holds:
            last_use.add(q)
    return outcomes, marks


def compare(jobs, marks):
    results = {name: tally(jobs, rows) for name, rows in marks.items()}
    for key in results:
        results[key]["extra"] = sum(
            row[q] == "hold" and old[q] == "pass"
            for (q, *_), row, old in zip(jobs, marks[key], marks["base"])
        )
        results[key]["overlap"] = sum(
            row[q] == "hold" and r[q] == "hold"
            for (q, *_), row, r in zip(jobs, marks[key], marks["return"])
        )
    return results


def execute(family, seeds):
    summary = {arm: {k: Counter() for k in METHODS} for arm in (*CONDITIONS, *STRESS)}
    for seed in seeds:
        current, answers = train(family, seed)
        ref = reference(family, seed)
        for arm, values in summary.items():
            jobs, marks = play(family, seed, arm, current, answers, ref)
            if arm == "wear":
                other, outs = train(family, seed, True)
                j2, m2 = play(
                    family, seed, arm, other, outs, reference(family, seed, True), True
                )
                names = dict(
                    zip(Machine(family, seed).q, Machine(family, seed, renamed=True).q)
                )
                assert j2 == [(names[q], x, y) for q, x, y in jobs]
                assert m2 == {
                    tag: [{names[q]: v for q, v in item.items()} for item in trace]
                    for tag, trace in marks.items()
                }
            for name, counts in compare(jobs, marks).items():
                values[name].update(counts)
    return summary


def compute(seeds):
    out = {}
    for family in FAMILIES:
        summary = execute(family, seeds)
        tests = {}
        if seeds == FRESH:
            base = summary["wear"]["base"]
            method = summary["wear"]["return"]
            tests = criteria({a: summary[a]["return"] for a in ("steady", "wear")})
            tests["more_first"] = method["hit"] - base["hit"] >= (
                16 if family == "store" else 0
            )
            tests["additional_cost"] = (
                20 * (method["cost"] - base["cost"]) <= base["correct"]
            )
            for arm in ("brief", "steady"):
                tests["vs_forever_" + arm] = (
                    summary[arm]["return"]["cost"] <= summary[arm]["forever"]["cost"]
                )
        rows = {
            a: {
                name: {
                    k: str(v) if isinstance(v, Fraction) else v for k, v in c.items()
                }
                for name, c in r.items()
            }
            for a, r in summary.items()
        }
        out[family] = {"tests": tests, "data": rows}
    if seeds == FRESH:
        out["strictly_better_on_brief"] = any(
            f["data"]["brief"]["return"]["cost"] < f["data"]["brief"]["forever"]["cost"]
            for f in out.values()
        )
    return out


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in (["dev"], ["held"], ["check"]):
        raise SystemExit("Use python -B transfer.py dev | held | check")
    dev = sys.argv[1:] == ["dev"]
    totals = compute(range(41, 47) if dev else FRESH)
    if sys.argv[1:] == ["check"]:
        assert totals == json.loads(
            Path(__file__).with_name("transfer.json").read_bytes()
        )
        print("second test matches")
    else:
        print(json.dumps(totals, sort_keys=True, indent=2))
