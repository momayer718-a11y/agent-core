"""Recount effects and information bounds on independently reconstructed jobs."""

from collections import Counter, defaultdict
from calendar_check import compare, duration, history, read, require, totals, write


def earliest(candidates):
    return min(candidates, default="")


def fork(a, b):
    return earliest(i for i in range(len(a)) if a[i][1] != b[i][1])


def assessed(spec, scenarios, complete=True):
    """The two treatment worlds must pass their tests separately."""
    e = spec.event
    data = {"pair": spec.key}
    start = e+2
    habit, stable, safe, no_loss = True, True, True, True
    early, late = (r["usual"] for r in scenarios)
    for branch, group in enumerate(scenarios):
        factual, keep, stop = (group[name] for name in ("usual", "keep", "quit"))
        true_use = True
        for side in ("a", "b"):
            seq = getattr(factual, side)
            target = int(side == "a")
            old = getattr(keep, side)
            immediate = getattr(stop, side)
            prior = getattr(group["now"], side)
            stable &= all(t[1] == target for t in seq[(4 if target else 0):start])
            habit &= (sum(map(duration, seq[4:6])) < sum(map(duration, prior[4:6]))
                      and seq[4][1] == seq[5][1] == target)
            difference = [a-b for a, b in zip(totals(old[start:]), totals(immediate[start:]))]
            if branch == 0:
                true_use &= max(difference) <= 0 and difference[0] < 0
            else:
                true_use &= min(difference) >= 0 and (not target or difference[0] > 0)
                no_loss &= all(duration(x) <= duration(y) for x, y in zip(seq[start:], old[start:]))
            delta = [a-b for a, b in zip(totals(seq[start:]), totals(old[start:]))]
            safe &= max(delta) <= 0 and (not (branch and target) or delta[0] < 0)
        data[("need", "free")[branch]] = int(true_use)
        label = ("stay", "away")[branch]
        drops = [i for i in range(start, len(factual.a)) if not factual.a[i][1]]
        first = min(drops, default="")
        back = earliest(i for i in range(start, len(factual.a))
                        if drops and i > drops[0] and factual.a[i][1])
        data[label + "_stop"] = first
        if not branch or complete:
            data[label + "_back"] = back
        if complete:
            data["hit_"+label] = factual.hits[e]
            data[label+"_read"] = earliest(i for i, x in enumerate(factual.a)
                                           if x[0] >= factual.a[e+1][4])
            data[label+"_load"] = factual.a[e+1][3] - factual.a[e+1][2]
            for name in ("hide", "body", "message", "cool", "other"):
                data[label+"_"+name] = fork(factual.a, group[name].a)
    stable &= early.a[:e+1] == late.a[:e+1]
    wrong = int(data["stay_stop"] != "")
    left = int(sum(x[1] for x in late.a[e+3:]) == 0)
    success = int(all((habit, stable, safe, no_loss, data["need"], data["free"], not wrong, left)))
    seen = earliest(i for i in range(len(early.a)) if history(early.a, i) != history(late.a, i))
    choice = fork(early.a, late.a)
    require(choice == "" or (seen != "" and seen <= choice), "unseen choice split")
    data.update(habit=int(habit), passive=int(stable), wrong=wrong, retired=left,
                no_worse=int(safe), intact=int(no_loss), success=success, visible=seen, choice=choice)
    if complete:
        data.update(physical=earliest(i for i, (u, v) in enumerate(zip(early.a, late.a))
                                      if u[3] != v[3]), effective=1+spec.load-spec.lead)
    return data


def add_costs(values, a, b):
    x, y = totals(a), totals(b)
    edges = [duration(old) - duration(new) for new, old in zip(a, b)]
    values.update(n=1, jobs=len(a), total=x[0], late=x[2], net=sum(edges),
                  hurt=int(any(i > j for i, j in zip(x, y))),
                  better=int(x[0] < y[0] and x[1] <= y[1] and x[2] <= y[2]),
                  worse_peak=int(x[1] > y[1]), more_late=int(x[2] > y[2]),
                  faster=sum(g > 0 for g in edges), slower=sum(g < 0 for g in edges),
                  saved=sum(g for g in edges if g > 0), lost=-sum(g for g in edges if g < 0),
                  wait=sum(r[1] for r in a), setup=sum(r[2]-r[0]-r[1] for r in a),
                  process=sum(r[3]-r[2] for r in a), notice=sum(r[4]-r[3] for r in a))
    values["worst"] = max(values["worst"], x[1])


class Costs:
    def __init__(self):
        self.book = defaultdict(Counter)

    def collect(self, worlds, e):
        for side in "ab":
            for branch, runs in enumerate(worlds):
                for start, codes in ((0, ("keep:plain", "usual:keep", "usual:plain", "usual:now")),
                                     (e+2, ("usual:keep", "quit:keep", "usual:quit", "hide:usual",
                                            "message:usual", "body:usual", "cool:usual", "other:usual"))):
                    for code in codes:
                        left, right = code.split(":")
                        key = (str(branch), ("post" if start else "all"), left, right, side)
                        add_costs(self.book[key], getattr(runs[left], side)[start:],
                                  getattr(runs[right], side)[start:])

    def verify(self, evidence, label):
        for row in read(evidence, label+"_bills"):
            key = tuple(row[s] for s in ("away", "window", "arm", "ref", "side"))
            compare(row, self.book.pop(key), "bills")
        require(not self.book, "missed ledgers")


class Ceiling:
    """An e+3 indistinguishability witness gives a lower bound on safe misses."""

    def __init__(self):
        self.families = defaultdict(list)
        self.traces = {}

    def add(self, spec, runs):
        k = tuple(x for j, x in enumerate(spec) if j not in (0, 4))
        self.families[k].append(spec)
        self.traces[spec.key] = tuple(r["keep"].a for r in runs)

    @staticmethod
    def distinction(trace, other):
        # When a, w, send are identical, the first of the two different
        # acknowledgements gives the earliest possible distinguishable call.
        require(all(u[:3] == v[:3] for u, v in zip(trace, other)), "different waiting paths")
        announce = min((min(u[4], v[4]) for u, v in zip(trace, other) if u[3:] != v[3:]),
                       default=None)
        if announce is None:
            return len(trace)
        return next((i for i, r in enumerate(trace) if r[0] >= announce), len(trace))

    def verify(self, evidence, batch, selected):
        actual = {r["pair"]: r for r in read(evidence, batch+"_bounds")}
        summary = Counter()
        for items in self.families.values():
            for x in items:
                e = x.event
                other = self.traces[x.key][1]
                n = len(other)
                first = {y.key: self.distinction(other, self.traces[y.key][0]) for y in items}
                late = [k for k, v in first.items() if v > e+3]
                within = first[x.key]
                earliest_read = max(e+2, max(first.values()))
                compare(actual.pop(x.key), dict(within="" if within == n else within,
                        certified=earliest_read if earliest_read < n else "",
                        same=int(x.key in late), count_early=sum(v > e+2 for v in first.values()),
                        count_deadline=len(late), witness=late[0] if late else "",
                        count_end=sum(v == n for v in first.values())), "upper bound")
                summary.update(n=1, same=int(x.key in late),
                               different=int(bool(late) and x.key not in late),
                               open=int(not late), selected=selected[x.key],
                               mismatch=int(selected[x.key] != int(not late)))
        require(not actual, "surplus certificates")
        return write([dict(batch=batch, **summary)])
