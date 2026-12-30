"""Score only complete workloads, always from physical arrival."""

from collections import Counter, defaultdict
from unittest import TestCase

from unfinished import bounds

CHECK = TestCase()
SIDES = "AB"
LAG = {"complete": (0, 0), "trial_late": (0, 8), "base_late": (8, 0), "both_late": (8, 8)}


def jobs(case):
    return {s + str(k): [s, 8*k+int(x), 1, 2]
            for s, word in zip(SIDES, case[1:3]) for k, x in enumerate(word)}


def times(work, trace):
    stamps = {}
    for side, word in zip(SIDES, trace[:2]):
        for k, c in enumerate(word):
            key = side + str(k)
            hold, queue = divmod(int(c), 3)
            offer = work[key][1]+hold
            stamps[key] = [offer, offer+queue, offer+queue+1]
    CHECK.assertEqual(set(work), set(stamps))
    CHECK.assertEqual(len(set(r[1] for r in stamps.values())), len(work))
    return stamps


def stats(work, stamps, partial=False):
    elapsed = {}
    for key, (side, at, need, limit) in work.items():
        if key in stamps:
            submitted, start, returned = stamps[key]
            CHECK.assertTrue(at <= submitted <= start < returned)
            CHECK.assertEqual(returned-start, need)
            elapsed[key] = returned-at
        else:
            CHECK.assertTrue(partial)
            elapsed[key] = need
    return {s: [sum(elapsed[k] for k in work if work[k][0] == s),
                max(elapsed[k] for k in work if work[k][0] == s),
                sum(elapsed[k] > work[k][3] for k in work if work[k][0] == s)]
            for s in SIDES}


def verdict(base, trial):
    diffs = [[x-y for x, y in zip(base[s], trial[s])] for s in SIDES]
    better = all(a > 0 and b >= 0 and c >= 0 for a, b, c in diffs)
    harmed = any(min(row) < 0 for row in diffs)
    gain, loss = [d[0] for d in diffs]
    return {"joint": better, "harmed": harmed, "neutral": all(not any(d) for d in diffs),
            "shift": gain+loss == 0 and gain != 0, "net": gain+loss,
            "sum_lower": gain+loss > 0, "sum_higher": gain+loss < 0,
            "both_totals_lower": min(gain, loss) > 0, "left_saved": gain, "right_saved": loss}


def detail(work, base, trial):
    result = verdict(stats(work, base), stats(work, trial))
    slower = sorted(k for k in work if trial[k][2] > base[k][2])
    faster = sorted(k for k in work if trial[k][2] < base[k][2])
    forks = [work[k][1] for k in work if trial[k][0] != base[k][0]]
    effects = [min(trial[k][2], base[k][2]) for k in slower + faster]
    result.update(count=1, each_safe=not slower, itemwise_joint=result["joint"] and not slower,
                  slowed_items=len(slower), faster_items=len(faster), some_slower=bool(slower),
                  same_actions=not forks, same_outcomes=not effects,
                  first_action=min(forks, default=None), first_effect=min(effects, default=None))
    return result


def _at(work, stamps, before, lag):
    view = {k: v for k, v in stamps.items() if v[2]+lag < before}
    lower = bounds(work, view, before)
    observed = stats(work, view, partial=True)
    for side in SIDES:
        CHECK.assertEqual([lower["floor"][side], lower["late_floor"][side]],
                          [observed[side][0], observed[side][2]])
    return observed, len(lower["missing"])


def partial(work, base, trial):
    boundary = 8*(len(work)//2-1)+7
    measured = [stats(work, v) for v in (base, trial)]
    true = verdict(*measured)["joint"]
    cached = {}
    for n, state in enumerate((base, trial)):
        for lag in (0, 8):
            cached[n, lag] = _at(work, state, boundary, lag)
            CHECK.assertEqual(_at(work, state, boundary+8, lag), (measured[n], 0))
    result = {}
    for name, (lag0, lag1) in LAG.items():
        b, mb = cached[0, lag0]
        a, ma = cached[1, lag1]
        maybe = verdict(b, a)["joint"]
        # With a complete base, even the minimum trial cost can rule out improvement.
        # A partial base supplies no such upper bound on its final totals.
        pending = bool(mb or ma)
        ruled_out = bool(not mb and ma and not maybe)
        result[name] = dict(count=1, true_joint=true, pretend_joint=maybe, false_joint=maybe and not true,
                            hidden_joint=true and not maybe, missing=mb+ma, pending=pending,
                            impossible=ruled_out, open=pending and not ruled_out)
        if ruled_out:
            CHECK.assertFalse(true)
    return result


def _add(total, key, comparison):
    bucket = total.setdefault(key, Counter())
    bucket.update({n: int(value) for n, value in comparison.items()
                   if n not in ("first_action", "first_effect")})


def workload(work, stamps, env):
    outside = sum(stamps[k][0]-v[1] for k, v in work.items())
    waiting = sum(start-offer for offer, start, end in stamps.values())
    ties = sum(start > offer for offer, start, end in stamps.values())
    return {"outside": outside, "queue": waiting, "service": len(work), "ties": ties,
            "retries": ties if env != "queue" else 0,
            "duration": outside+waiting+len(work)}


def summarize(records, labels):
    totals, actions, delays, timings = {}, {}, {}, []
    for item in records:
        case, arms = item["case"], item["arms"]
        env = case[0]
        work = jobs(case)
        runs = {k: times(work, value) for k, value in arms.items()}
        scores, budget, lag = [d.setdefault(env, {}) for d in (totals, actions, delays)]
        when = {}
        for name, trace in runs.items():
            _add(budget, name, workload(work, trace, env))
            if name != "now":
                trial = detail(work, runs["now"], trace)
                _add(scores, name, trial)
                if name in labels:
                    when[name] = [trial["first_action"], trial["first_effect"]]
        for v in labels:
            for control in ("fixed", v+"_mismatch", v+"_rotate", v+"_replace"):
                diff = detail(work, runs[control], runs[v])
                _add(scores, v+"_vs_"+control, diff)
                if control == v+"_replace":
                    when[v].extend([diff["first_action"], diff["first_effect"]])
            if len(labels) > 1 and v != labels[0]:
                _add(scores, v+"_vs_"+labels[0], detail(work, runs[labels[0]], runs[v]))
            for condition, counts in partial(work, runs["now"], runs[v]).items():
                _add(lag.setdefault(v, {}), condition, counts)
        timings.append(when)
    return {"scores": totals, "work": actions, "receipts": delays, "timing": timings}
