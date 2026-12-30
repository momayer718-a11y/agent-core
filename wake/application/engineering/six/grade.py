"""Compare fully drained runs. The stage labels and comparisons are never agent inputs."""

from collections import Counter
from unittest import TestCase

from prefixcert import certify

T = TestCase()


def duration(trace, end=12):
    return [[r[3]-r[0] for r in side[:end]] for side in trace[:2]]


def stats(trace, end=12):
    return [[sum(v), max(v), sum(t > 2 for t in v)] for v in duration(trace, end)]


def different(x, y, side, index):
    return next((k for k, (i, j) in enumerate(zip(x[side], y[side]))
                 if i[index] != j[index]), None)


def contrast(before, after, end=12):
    old, new = stats(before, end), stats(after, end)
    harmed = [any(x < y for x, y in zip(a, b)) for a, b in zip(old, new)]
    saved = [u[0]-v[0] for u, v in zip(old, new)]
    slow = [sum(u < v for u, v in zip(a, b))
            for a, b in zip(duration(before, end), duration(after, end))]
    fast = [sum(u > v for u, v in zip(a, b))
            for a, b in zip(duration(before, end), duration(after, end))]
    gain = saved[0] > 0 and not any(harmed)
    def ties(trace):
        return sum(s != "." for s in trace[4][:end])
    return dict(count=1, gain=int(gain), clean=int(gain and not any(slow)),
                both=int(gain and saved[1] > 0), harm=int(any(harmed)),
                hurt_a=int(harmed[0]), hurt_b=int(harmed[1]),
                transfer=int(saved[0] > 0 and saved[1] < 0),
                a_saved=saved[0], b_saved=saved[1], net=sum(saved),
                a_slower=slow[0], b_slower=slow[1], a_faster=fast[0], b_faster=fast[1],
                slower=int(any(slow)), more_ties=int(ties(after) > ties(before)),
                fewer_ties=int(ties(after) < ties(before)),
                extra_ties=ties(after)-ties(before), unchanged=int(old == new))


def state(hold, stop):
    d = contrast(hold, stop)
    if d["gain"]:
        return "helps"
    if d["harm"]:
        return "harms"
    return "identical" if hold[:2] == stop[:2] else "other"


def certificates(trace, candidate, period):
    if candidate is None or candidate == 11:
        return None
    at = candidate+1
    stamps = [[a, a, send, done, known] for a, wait, send, done, known in trace[0]]
    out = [stamps[at][0]]
    for extra in (0, period, None):
        stamps[candidate][4] = None if extra is None else trace[0][candidate][4]+extra
        out.append(certify(stamps)[at][1])
    return out


def brief(record, variants):
    spec, arms, calm = record["case"], record["arms"], record["calm"]
    keep, stop = arms["keep"], arms["stop"]
    cand = spec[-1].find("1")
    cand = None if cand < 0 else cand
    boundary = cand+1 if cand is not None else 12
    cost = contrast(calm, keep, boundary)
    T.assertEqual(keep[0][0][1], 0)
    T.assertTrue(all(r[1] == 1 for r in keep[0][1:]))
    for t in arms.values():
        T.assertEqual(t[0][0][1], 0)
        for k in range(6):
            for side in (0, 1):
                T.assertEqual(t[side][k][0], keep[side][k][0])
    # The habit must help on the common six-wave prefix before any shift.
    T.assertEqual(contrast(arms["direct"], keep, 6)["gain"], 1)
    kind = state(keep, stop)
    by = {k: contrast(keep, trace) for k, trace in arms.items() if k != "keep"}
    by["calendar"] = contrast(calm, keep)
    by["before"] = cost
    by["old"] = contrast(arms["direct"], keep, 6)
    entries = {}
    for label in variants:
        actual = arms[label]
        masked, swapped = arms[label+"_mask"], arms[label+"_swap"]
        times = []
        for compare in (keep, masked, swapped):
            times.extend([different(compare, actual, 0, 1), different(compare, actual, 0, 3),
                          different(compare, actual, 1, 3)])
        for trial in (actual, masked, swapped):
            for s in (0, 1):
                # A later receipt is not a change to the candidate's physical operation.
                T.assertEqual([r[:4] for r in trial[s][:boundary]], [r[:4] for r in keep[s][:boundary]])
            T.assertEqual(trial[4][:boundary], keep[4][:boundary])
            T.assertIn(trial[:2], [keep[:2], stop[:2]])
        act = times[0] is not None
        T.assertEqual(masked[:2], keep[:2])
        T.assertEqual(actual[:2], stop[:2] if act else keep[:2])
        if act:
            T.assertEqual(times[0], boundary)
        free = by[label]["gain"] and not (cost["slower"] or cost["more_ties"])
        by[label+"_vs_mask"] = contrast(masked, actual)
        by[label+"_vs_swap"] = contrast(swapped, actual)
        by[label+"_vs_gap"] = contrast(arms["gap"], actual)
        code = kind+"_"+("drop" if act else "stay")
        by[label+"_choices"] = dict(count=1, drop=int(act), missed=int(kind == "helps" and not act),
            false_stop=int(act and kind == "harms"), clean_start=int(free),
            absent=int(cand is None), last=int(cand == 11), flipped=int(times[6] is not None),
            available=int(cand is not None and cand < 11), **{code: 1})
        entries[label] = times
    return by, dict(at=cand, force=kind, decisions=entries, cert=certificates(keep, cand, spec[4]))


def report(data, variants):
    aggregate = {}
    rows = []
    for record in data:
        groups = ("all", *record["case"][:2], "gate"+str(record["case"][2]), record["case"][3])
        counts, sample = brief(record, variants)
        rows.append(sample)
        for group in groups:
            out = aggregate.setdefault(group, {})
            for label, metrics in counts.items():
                out.setdefault(label, Counter()).update(metrics)
    return dict(counts=aggregate, timing=rows)
