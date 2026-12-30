"""First development step and its frozen transfer procedure."""

from collections import Counter, defaultdict
from pathlib import Path

from crossings import ARMS, PARTIES, START, STOP, TIME, WAIT, cases, experiment, jobs
from measure import (Audit, Change, changes, chance, encode, flags_line, markers,
                     strata, total)


def check_clock(orders, trace):
    for n, row in enumerate(jobs(orders, trace)):
        if any(not a <= a+w == s < d == k for a, w, s, d, k in row):
            raise ValueError("chronology")
        if n+1 < STOP and max(x[3] for x in row) >= min(orders[n+1]):
            raise ValueError("undrained")


def design(case, orders, traces):
    # Local evidence at the arrival of the early job, and one decision later.
    def view(end):
        at = orders[end][0]
        return tuple((at-orders[n][0], WAIT[code][0], TIME[code][0])
                     for n, code in enumerate(traces["L"][:end]))

    h = case.h
    if chance(h) != "live":
        return None
    return view(h), view(h+1), WAIT[traces["L"][h+1]][0]


def stage_one(length):
    outputs = {}
    groups = defaultdict(Counter)
    details = defaultdict(list)
    scores = Audit()
    upstream = {}
    header = ["b", "c", "d", "e", "h", *ARMS, "status", "act", "miss", "valid",
              "net", "natural_net", *[p+"_"+f for p in PARTIES for f in Change._fields]]
    for case in cases(length):
        orders, traces = experiment(case)
        for label in ARMS:
            if label != "R":
                check_clock(orders, traces[label])
        k = traces["K"]
        warm = changes(traces["I"], k, 0, START)
        lk = changes(k, traces["L"])
        kr = changes(traces["R"], k)
        observed = markers(case, traces, lk, warm)
        scopes = strata(case)
        for group in scopes:
            groups[group].update(observed)
        selected = ("valid",) if observed["valid"] else ()
        common = (*scopes[:4], *selected)
        scores.record("K-I.warm", warm, common)
        scores.record("L-K", lk, common)
        scores.record("K-R", kr, common)
        for mode in "MXDI":
            scores.record(mode+"-K", changes(k, traces[mode]), common)
        details[case.b].append([*case, *(traces[arm].hex() for arm in ARMS),
                                chance(case.h), int(observed["act"]), int(observed["miss"]),
                                int(observed["valid"]), total(lk), total(kr),
                                *(x for delta in lk for x in delta)])
        # Collapse identical upstream exposures, then explicitly compare views.
        entry = (design(case, orders, traces), tuple(bytes(x >> 6 for x in traces[arm])
                                                    for arm in ARMS))
        if upstream.setdefault((case.b, case.h), entry) != entry:
            raise ValueError("downstream affected upstream observation")

    summary = [["b", "h", "earlier_view", "next_view", "wait", *ARMS]]
    first, second = {}, {}
    for (b, h), (views, up) in sorted(upstream.items()):
        if views is None:
            labels = ("", "", "")
        else:
            pre, post, action = views
            labels = (first.setdefault(pre, len(first)), second.setdefault(post, len(second)),
                      action)
        summary.append([b, h, *labels, *("".join(map(str, trace)) for trace in up)])
    for b, records in details.items():
        outputs["cases_"+b+".csv"] = encode([header] + records)
    outputs["upstream.csv"] = encode(summary)
    outputs["counts.csv"] = flags_line(groups)
    outputs["costs.csv"] = scores.export()
    return outputs


def save(payload, tag):
    for name, data in payload.items():
        if len(data) >= 4_000_000:
            raise ValueError("split output before saving")
        with Path(tag+"_"+name).open("xb") as f:
            f.write(data)


if __name__ == "__main__":
    save(stage_one(2), "dev")
