"""Independent arithmetic check of both substitutions and every retained witness."""

from collections import Counter
from functools import lru_cache
from itertools import groupby
import json
from pathlib import Path
import sys

import audit_core as core

DOUBLE = {"near": ((4, 2), (0, 1)), "far": ((4, 2), (9, 1))}
SINGLE = {"stay": ((0, 2),), "move": ((4, 2),), "short": ((0, 1),)}


def window(q, p, w, early, loads, lag=0):
    # Sort releases and sum busy intervals. Jobs entering on the same tick
    # share one three-tick stoppage. B wins the tie, never passes an older job.
    now = q*16
    releases = [(x, k, d) for k, (x, d) in enumerate(loads, 1)]
    releases.append((p+w-early, 0, 1))
    ordered = sorted(releases, key=lambda r: (r[0], r[1] == 0))
    free = -1
    rows = [None]*len(ordered)
    for t, group in groupby(ordered, key=lambda r: r[0]):
        jobs = list(group)
        free = max(free, t+(3 if len(jobs) > 1 else 0))
        for _, k, duration in jobs:
            start = free
            free += duration
            rows[k] = (now+(t if k else -early), 0 if k else w, 0 if k else p,
                       now+t, now+start, now+free, now+free+(0 if k else lag))
    if free > 15:
        raise ValueError("window overflow")
    return tuple(rows)


window = lru_cache(maxsize=4096)(window)


def interval(row, deadline):
    at, wait, prep, send, begin, end, known = row
    if not at+prep+wait == send <= begin < end <= known:
        raise ValueError("physical order")
    return (end-at, wait, prep, end-begin, deadline+prep)


def costs(before, after):
    def side(rows, who):
        return [(interval(job, 2 if who else 3),)*2 for row in rows
                for job in (row[1:] if who else row[:1])]
    return [core.score(side(before, k), side(after, k))[0] for k in (0, 1)]


def singles():
    rows = []
    for m, loads in SINGLE.items():
        for p, w in ((0, 2), (4, 2), (6, 0), (4, 0)):
            for e in (0, 1):
                rows.append(dict(mode=m, early=e, jobs=window(1, p, w, e, loads)))
    return rows


def price():
    table = {}
    for p in range(1, 11):
        scenes = {}
        for name, loads in DOUBLE.items():
            normal = window(1, p, 0, 0, loads)
            early = window(1, p, 0, 1, loads)
            scenes[name] = dict(normal=normal, early=early, change=costs([normal], [early]))
        # The single-tick jobs can affect an immediate one-tick A only on a tie.
        kind = "gain" if p in (1, 10) else ("loss" if p == 9 else "neither")
        table[str(p)] = dict(kind=kind, paid=p in (1, 5, 6, 10), scenes=scenes)
    return table


def exactly_one(n):
    result = {}
    cut = 160+64*n
    for m in SINGLE:
        census = {}
        for work, label in enumerate(("short_work", "long_work")):
            count = 8*n
            times = [16*q+2+4*work+int(m == ("move" if work else "stay"))+lag
                     for q in range(11, 10+4*n, 2) for lag in (0, 10, 32, 64)]
            delivered = sum(t <= cut for t in times)
            enables = m == "move" or (m == "short" and work == 0)
            drop = delivered if enables else 0
            congested = m == ("move" if work else "stay")
            census[label] = dict(runs=count, in_time=delivered, unavailable=count-delivered,
                                 stop=drop, ordinary_stop=0, masked_stop=0,
                                 natural_cost=count*congested, natural_cost_b=0,
                                 win=drop*(m == "move"), hurt=drop*(m != "move"),
                                 saved_a=drop*(6 if m == "move" else -6),
                                 saved_b=-9*drop*(m == "short"))
        result[m] = census
    return result


def first_ten():
    return [window(q, 6 if q in (4, 5, 8, 9) else 0, 2 if q in (2, 3, 6, 7) else 0,
                   int(q in (7, 9)), SINGLE["move" if q == 0 else "stay"]) for q in range(10)]


def model_double(n, m, count):
    # Count of early six-tick preparations is sufficient for all service costs.
    loads = DOUBLE[m]
    initial = first_ten()
    def busy(hits):
        return initial+[window(10, 0, 2, 0, loads)]*(2*n)+[
            window(11, 6, 0, int(k < hits), loads) for k in range(2*n)]
    regular, actual = busy(0), busy(count)
    held = [window(12, 0, 2, 0, loads)]*3
    released = [window(12, 0, 0, 0, loads)]*3
    base = actual+held
    return (costs(regular+held, base), (costs(base, base), costs(base, actual+released)),
            (costs(held, held), costs(held, released)))


def double_book(n):
    # Unlike the replay, work with how many timely short and long receipts
    # there can be, and how many long jobs were early in total.
    count = Counter()
    cut = 160+64*n
    for i in range(8*4**n):
        lag, early, _ = core.history(n, i)
        short = any(16*q+2+lag <= cut for q in early[0])
        long = any(16*q+7+lag <= cut for q in early[1])
        count[len(early[1]), short, long] += 1
    sites = {}
    for name in DOUBLE:
        arms = {}
        arrival = core.metric()
        ledger = [model_double(n, name, k) for k in range(n+1)]
        for (hits, short, long), multiplicity in count.items():
            normal, full, last = ledger[hits]
            core.include(arrival, normal, multiplicity)
            answers = dict(keep=False, stop=True, erase=None, tail=None,
                           own=short or None, peer=long or None, either=(short or long) or None,
                           both=(short and long) or None)
            for method, vote in answers.items():
                if method not in arms:
                    arms[method] = dict(choices=Counter(), fork=Counter(), effect=Counter(),
                                        all=core.metric(), last=core.metric())
                book = arms[method]
                drop = (vote is True)
                moved = multiplicity*drop
                book["choices"].update(dict(runs=multiplicity, dropped=moved, safe=moved*(name == "far"),
                                            mistaken=moved*(name == "near"), kept=multiplicity*(vote is False),
                                            pending=multiplicity*(vote is None), other=0,
                                            missed=(multiplicity-moved)*(name == "far")))
                book["fork"][str(cut) if drop else "-"] += multiplicity
                book["effect"][str(cut+1) if drop else "-"] += multiplicity
                core.include(book["all"], full[drop], multiplicity)
                core.include(book["last"], last[drop], multiplicity)
        sites[name] = dict(arrival=arrival, arms=arms)
    pairs = 8*4**n
    both = sum(v for (_, x, y), v in count.items() if x and y)
    stats = dict(pairs=pairs, physical=pairs, visible=pairs, packet=pairs, decisions=pairs,
                 opposite=pairs, complete=pairs, both_stop=both)
    # Late suffixes for a final short job have three distinct shapes. For a
    # final long job the ten-tick delay also masks the very last completion.
    kinds = dict(history=7*4**n, packet=4, complete=2*4**n)
    classes = {k: dict(groups=v, conflict=v, minimum=pairs) for k, v in kinds.items()}
    return dict(summary=stats, classes=classes, sites=sites)


def traces(n):
    fixtures = [("peer_only", [13], 0), ("both", [11, 13], 0),
                ("edge", [9+4*n], 10), ("none", [], 0)]
    last = 10+4*n
    for name, early, lag in fixtures:
        for mode, loads in {**SINGLE, **DOUBLE}.items():
            rows = first_ten()
            for q in range(10, last):
                p, w = (0, 2) if q % 4 in (2, 3) else (6, 0)
                rows.append(window(q, p, w, int(q in early), loads, lag))
            def ending(w):
                return [window(q, 0, w, 0, loads) for q in range(last, last+3)]
            info = []
            kept = []
            for i in range(1, last):
                at, wait, p, send, _, end, known = rows[i][0]
                span = end-send if known <= 16*last else None
                info.append((at-rows[i-1][0][0], wait, p, span))
            for p in (0, 6):
                keep = [x for x in info if x[0] == 15 and x[2] == p and x[3] is not None]
                kept += keep[:1]+keep[-1:] if len(keep) > 1 else keep
            first = None if 11 not in early else mode != "stay"
            last_shifted = mode in ("move", "near", "far")
            second = None if name == "none" or (name == "edge" and last_shifted) else last_shifted
            votes = dict(**core.test_values(first, second), erase=None, tail=None, keep=False, stop=True)
            yield dict(scenario=name, mode=mode, cut=16*last, prefix=rows, keep=ending(2),
                       stop=ending(0), local=info, handed=[16, 2, kept], choice=votes)


def independent(n):
    return core.bare(dict(data=dict(substitution=core.predicted(n, True), exactly_one=exactly_one(n),
                                   double=double_book(n), table=singles(), price=price()),
                          traces=list(traces(n))))


def calibration():
    return core.compare(core.read("calibration.json"), independent(2), "calibration")


def all_checks():
    result = dict(dev=core.check_data("dev.json", 2), main=core.check_data("main.json", 4),
                  calibration=calibration())
    rows = Path(__file__).with_name("traces.jsonl").read_text(encoding="utf-8").splitlines()
    wanted = independent(4)
    result["controls"] = core.compare(core.read("controls.json"), wanted["data"], "controls")
    result["traces"] = core.compare([json.loads(line) for line in rows], wanted["traces"], "traces")
    return dict(scalars=result, total=sum(result.values()), witnesses=len(rows))


if __name__ == "__main__":
    if sys.argv[1:] == ["dev"]:
        print(calibration())
    elif sys.argv[1:] == ["main"]:
        print(json.dumps(all_checks(), sort_keys=True, separators=(",", ":")))
    else:
        raise SystemExit("select dev or main")
