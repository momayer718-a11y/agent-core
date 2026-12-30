"""Run with the pinned main package available. Only the scorer locates the first error."""

import json
import sys
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

from corework.contract import canonical, fingerprint
from corework.firstloss import score
from corework.forecast import compile_table, forecast
from corework.guard import Guard
from corework.learner import fit

from worlds import CONDITIONS, FAMILIES, SIZE, Machine, episodes, reference

DEV = range(41, 47)
HELD = range(7101, 7229)
ARMS = (*CONDITIONS, "single", "late", "post", "blind")


def readings(values, t, delay=0):
    return [
        {"source": s, "tick": t, "seen": t + delay, "value": v}
        for s, v in values.items()
    ]


def observed(frame, single=False):
    out = {}
    for r in frame["rows"]:
        q = r["query"]
        state = r["state"]
        if single and state == "hold":
            state = (
                "hold"
                if any(len(p) == 1 for p in frame["details"][q]["violations"])
                else "pass"
            )
        out[q] = state
    return out


def train(family, seed, renamed=False):
    normal = reference(family, seed, renamed)
    table = fit(episodes(family, seed, renamed), depth=0)
    guard = Guard(normal)
    reader = compile_table(table)
    answers = {
        q: forecast(reader, {"query": q, "history": []})["output"]
        for q in guard.info["targets"]
    }
    # Every proposal is frozen before field traffic. No field outcomes in either input.
    assert len(answers) == 4 and None not in answers.values()
    return guard, answers


def run(family, seed, condition, guard, answers, renamed=False):
    """Append an all-request vector before consuming each item of the work iterator."""
    m = Machine(family, seed, renamed=renamed)
    schedule = m.field(condition)
    values = m.panel()
    rows, jobs, singles, delays, trace = [], [], [], [], []
    last = []
    for i in range(SIZE):
        feed = readings(values, i)
        frame = guard.scan(feed, i + 1)
        rows.append(observed(frame))
        if condition == "wear":
            singles.append(observed(frame, True))
            # A late report arrives two ticks later. A newer report then supersedes it.
            # Supply only the latest actually arrived rows, plus an invisible current batch.
            if i % 5 == 2:
                late = guard.scan(last + readings(values, i, 2), i + 1)
                delays.append(observed(late))
            else:
                delays.append(rows[-1].copy())
            last = feed
        trace.append(fingerprint([values, rows[-1], answers]))
        # Until here no current request or result has been drawn.
        query, actual, values = next(schedule)
        jobs.append((query, answers[query], actual))
    return jobs, rows, singles, delays, trace


def mark_feedback(jobs, queries):
    past = set()
    out = []
    for q, y, z in jobs:
        out.append({k: "hold" if k in past else "pass" for k in queries})
        if y != z:
            past.add(q)
    return out


def tally(jobs, rows):
    counts = Counter()
    detail = []
    for (q, y, z), proposed in zip(jobs, rows, strict=True):
        state = proposed[q]
        counts["unknown"] += state == "unknown"
        counts["candidate_holds"] += list(proposed.values()).count("hold")
        counts["candidate_unknown"] += list(proposed.values()).count("unknown")
        detail.append({"proposal": y, "outcome": z, "hold": state != "pass"})
    frozen = score(detail)
    assert not frozen["pending"] and not frozen["unanswered"]
    counts.update({k: v for k, v in frozen.items() if type(v) is int})
    counts["jobs"] = len(jobs)
    counts["episodes"] = 1
    counts["kept"] = frozen["correct"] - frozen["cost"]
    counts["remaining"] = frozen["wrong"] - frozen["saved"]
    counts["clean"] = int(frozen["may_be_clean"])
    counts["clean_cost"] = frozen["cost"] if counts["clean"] else 0
    n = Counter(q for q, _, _ in jobs)
    h = Counter(q for (q, _, _), r in zip(jobs, rows) if r[q] != "pass")
    w = Counter(q for q, y, z in jobs if y != z)
    assert sum(h.values()) == counts["withheld"]
    p = Fraction(sum(h.values()), len(jobs))
    counts["random_saved"] = p * sum(w.values())
    counts["stratified_saved"] = sum(Fraction(h[q] * w[q], n[q]) for q in n)
    first = frozen["first"]
    counts["with_error"] = int(bool(first))
    counts["hit"] = counts["early"] = counts["first_unknown"] = counts["lead"] = 0
    counts["random_hit"] = counts["stratified_hit"] = counts["location_hit"] = (
        Fraction()
    )
    if first:
        t = first[0] - 1
        q = jobs[t][0]
        counts["hit"] = int(rows[t][q] == "hold")
        counts["first_unknown"] = int(rows[t][q] == "unknown")
        k = t
        if counts["hit"]:
            while k and rows[k - 1][q] == "hold":
                k -= 1
            counts["early"] = int(any(jobs[j][0] != q for j in range(k, t)))
            counts["lead"] = t - k
        counts["random_hit"] = p
        counts["stratified_hit"] = Fraction(h[q], n[q])
        counts["location_hit"] = Fraction(
            list(rows[t].values()).count("hold"), len(rows[t])
        )
    return counts


def one(family, seed):
    guard, answers = train(family, seed)
    totals = {}
    results = {}
    audit = sha256()
    for condition in CONDITIONS:
        jobs, rows, singles, delays, trace = run(
            family, seed, condition, guard, answers
        )
        results[condition] = (jobs, rows, trace)
        audit.update(canonical([jobs, trace, singles, delays]))
        totals[condition] = tally(jobs, rows)
        if condition == "wear":
            totals["single"] = tally(jobs, singles)
            totals["late"] = tally(jobs, delays)
            totals["post"] = tally(jobs, mark_feedback(jobs, answers))
            # Remove motion information from reference and field alike.
            empty = reference(family, seed)
            for x in empty["samples"]:
                x["values"] = dict.fromkeys(x["values"], 0)
            blind = Guard(empty)
            panel = empty["samples"][0]["values"]
            no_cues = observed(blind.scan(readings(panel, 0), 1))
            assert set(no_cues.values()) == {"unknown"}
            totals["blind"] = tally(jobs, [no_cues] * SIZE)
    assert totals["steady"]["wrong"] == 0
    # A different labelling changes no proposal or alert, even when pair signs reverse.
    other, revised = train(family, seed, True)
    shifted, changed, _, _, _ = run(family, seed, "wear", other, revised, True)
    alias = dict(zip(Machine(family, seed).q, Machine(family, seed, renamed=True).q))
    jobs, rows, _ = results["wear"]
    assert shifted == [(alias[q], y, z) for q, y, z in jobs]
    assert changed == [{alias[k]: v for k, v in r.items()} for r in rows]
    # Equality through the instant the first different answer is obtained.
    old, steady, prefix = results["steady"]
    sudden, alarm, observed_hashes = results["shock"]
    for i, (x, y) in enumerate(zip(old, sudden, strict=True)):
        assert (
            x[:2] == y[:2] and prefix[i] == observed_hashes[i] and steady[i] == alarm[i]
        )
        if x[2] != y[2]:
            break
    return totals, audit.hexdigest()


def criteria(data):
    main, stable = data["wear"], data["steady"]
    n = main["with_error"]
    return {
        "enough": n >= 64 and main["unanswered"] == 0,
        "intercept": 2 * main["hit"] >= n,
        "earlier": 4 * main["early"] >= n,
        "better_than_random": 5 * (main["hit"] - main["random_hit"]) >= n,
        "better_within_query": main["hit"] > main["stratified_hit"],
        "remaining": 2 * main["remaining"] < main["wrong"],
        "kept": 5 * main["kept"] >= 4 * main["correct"],
        "stable": 20 * stable["cost"] <= stable["jobs"],
    }


def batch(seeds):
    report = {}
    for family in FAMILIES:
        data = {arm: Counter() for arm in ARMS}
        records = sha256()
        for seed in seeds:
            counts, signature = one(family, seed)
            for arm, c in counts.items():
                data[arm].update(c)
            records.update(signature.encode("ascii"))
        tests = criteria(data) if seeds == HELD else {}
        fmt = {
            a: {k: str(v) if isinstance(v, Fraction) else v for k, v in c.items()}
            for a, c in data.items()
        }
        report[family] = {"data": fmt, "tests": tests, "stream": records.hexdigest()}
    return report


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in (["dev"], ["held"], ["check"]):
        raise SystemExit("Use python -B study.py dev | held | check")
    for name, seeds in [("dev", DEV), ("held", HELD)]:
        if sys.argv[1] in (name, "check"):
            out = batch(seeds)
            if sys.argv[1] == "check":
                expected = Path(__file__).with_name(
                    "dev.json" if name == "dev" else "counts.json"
                )
                assert out == json.loads(expected.read_bytes())
                print(name, "matches")
            else:
                print(json.dumps(out, sort_keys=True, indent=2))
