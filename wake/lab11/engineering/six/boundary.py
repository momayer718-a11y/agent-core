"""Registered work substitutions, a second job and complete timing witnesses."""

from collections import Counter, defaultdict
from functools import lru_cache
import sys

from inherit import decide, hand
from press import MODES, Job, calendars, check, end, legacy, middle, old, pair
from study import (RULES, add_metric, arm_record, empty_metric, encode, grade,
                   outcome, run, store_arm)

DOUBLE = {"near": 0, "far": 9}


def triple(q, prep, advance, wait, extra, lag):
    # Keep job identities in fixed role order even if the two B arrivals cross.
    t0 = q*16
    at = (t0-advance, t0+4, t0+extra)
    send = (at[0]+prep+wait, *at[1:])
    work = (1, 2, 1)
    left = [None]*3
    done = [None]*3
    start = [None]*3
    slot, jam, line = None, 0, []
    for t in range(t0-1, t0+15):
        coming = [k for k in (1, 2, 0) if send[k] == t]
        if len(coming) > 1:
            jam = 3
        line.extend(coming)
        if slot is None and jam == 0 and line:
            slot = line.pop(0)
            start[slot], left[slot] = t, work[slot]
        if slot is not None:
            left[slot] -= 1
            if left[slot] == 0:
                done[slot] = t+1
                slot = None
        if jam:
            jam -= 1
    check(left == [0, 0, 0] and not line, "not clear")
    check(len({t for a, b in zip(start, done) for t in range(a, b)}) == sum(work), "double booking")
    return tuple(Job(at[k], wait if k == 0 else 0, prep if k == 0 else 0, send[k], start[k],
                     done[k], done[k]+(lag if k == 0 else 0)) for k in range(3))


triple = lru_cache(maxsize=1024)(triple)


def wide_score(before, after, changed=False):
    # Use A once per window, B once per actual job, including the additional one.
    def flatten(rows):
        return [(row[0], j) for row in rows for j in row[1:]]
    return [grade(before, after, changed)[0], grade(flatten(before), flatten(after), changed)[1]]


def single_windows():
    rows = []
    for mode, other in MODES.items():
        for p, w in ((0, 2), (4, 2), (6, 0), (4, 0)):
            for e in (0, 1):
                rows.append(dict(mode=mode, early=e, jobs=pair(1, p, e, w, other, 0)))
    return rows


def price():
    table = {}
    for prep in range(1, 11):
        scenes = {}
        seen = {}
        for mode, extra in DOUBLE.items():
            normal, early = [triple(1, prep, advance, 0, extra, 0) for advance in (0, 1)]
            scenes[mode] = dict(normal=normal, early=early, change=wide_score([normal], [early], True))
            seen[mode] = (normal[0], early[0])
        flags = tuple(a != b for a, b in zip(seen["near"], seen["far"]))
        kind = {(False, True): "gain", (True, False): "loss", (True, True): "still",
                (False, False): "neither"}[flags]
        paid = any(s["slower"] for x in scenes.values() for s in x["change"])
        table[str(prep)] = dict(kind=kind, paid=paid, scenes=scenes)
    return table


def warm():
    low, high = [old(use, 6, 0) for use in (False, True)]
    def select(rows, p):
        return [r for r in rows[2:] if r[0].prep == p]
    return dict(all=grade(low, high), short=grade(select(low, 0), select(high, 0)),
                long=grade(select(low, 6), select(high, 6)))


def just_one(n):
    base = old(True, 6, 0)
    cut = 16*(10+4*n)
    stats = {m: {k: Counter() for k in ("short_work", "long_work")} for m in MODES}
    for pattern, flip, lag in calendars(n):
        if sum(pattern) != 1:
            continue
        idx = 2*pattern.index(1)+1
        for mode in MODES:
            ordinary, actual = [base+middle(bits, flip, lag, mode, 2, 6, 0)
                                for bits in ((0,)*len(pattern), pattern)]
            field = actual[10+idx][0]
            long = field.prep == 6
            target = stats[mode]["long_work" if long else "short_work"]
            h = legacy(actual, cut)
            rule = "peer" if long else "own"
            choice = decide(h, True)[rule]
            counter = decide(legacy(ordinary, cut), True)[rule]
            mask = list(h)
            mask[9+idx] = mask[9+idx][:3]+(None,)
            masked = decide(mask, True)[rule]
            continuing = end(len(actual), 2, mode)
            final = end(len(actual), 0 if choice is True else 2, mode)
            natural = grade(ordinary+continuing, actual+continuing, True)
            effect = grade(actual+continuing, actual+final)
            target.update(dict(runs=1, in_time=int(field.known <= cut), unavailable=int(choice is None),
                               stop=int(choice is True), ordinary_stop=int(counter is True),
                               masked_stop=int(masked is True), natural_cost=-natural[0]["saved"],
                               natural_cost_b=-natural[1]["saved"], win=int(outcome(effect) == "save"),
                               hurt=int(outcome(effect) == "hurt"), saved_a=effect[0]["saved"],
                               saved_b=effect[1]["saved"]))
    return stats


def double_prefix(base, pattern, flip, lag, extra):
    prefix = list(base)
    for i, e in enumerate(pattern):
        p, w = (6, 0) if (i+flip) % 2 else (0, 2)
        for advance in (0, e):
            prefix.append(triple(len(prefix), p, advance, w, extra, lag))
    return tuple(prefix)


def double_tail(q, wait, extra):
    return tuple(triple(k, 0, 0, wait, extra, 0) for k in range(q, q+3))


def record_double(base, pattern, flip, lag, extra, book):
    normal = double_prefix(base, (0,)*len(pattern), flip, lag, extra)
    pre = double_prefix(base, pattern, flip, lag, extra)
    cut = 16*len(pre)
    history = legacy(pre, cut)
    packet = hand(history, separate=True)
    answers = decide(history, True)
    stay, drop = [double_tail(len(pre), w, extra) for w in (2, 0)]
    before = pre+stay
    add_metric(book["arrival"], wide_score(normal+stay, before, True))
    full = [wide_score(before, pre+t) for t in (stay, drop)]
    last = [wide_score(stay, t) for t in (stay, drop)]
    effect = min(min(a.done, b.done) for x, y in zip(stay, drop) for a, b in zip(x, y)
                 if a.done != b.done)
    label = outcome(full[1])
    check(label == outcome(last[1]), "prefix masks effect")
    for k in RULES:
        store_arm(book["arms"][k], answers[k], full, last, cut, effect, label)
    return (tuple(row[0] for row in pre), history, packet, answers, label,
            legacy(pre, max(cut, max(row[0].known for row in pre))))


def ambiguity(n):
    base = old(True, 6, 0)
    scenes = {m: dict(arrival=empty_metric(), arms={k: arm_record() for k in RULES}) for m in DOUBLE}
    counts = Counter()
    groups = {k: defaultdict(Counter) for k in ("history", "packet", "complete")}
    for pattern, flip, lag in calendars(n):
        x, y = [record_double(base, pattern, flip, lag, extra, scenes[m])
                for m, extra in DOUBLE.items()]
        counts.update(dict(pairs=1, physical=int(x[0] == y[0]), visible=int(x[1] == y[1]),
                           packet=int(x[2] == y[2]), decisions=int(x[3] == y[3]),
                           opposite=int({x[4], y[4]} == {"save", "hurt"}), complete=int(x[5] == y[5]),
                           both_stop=int(x[3]["both"] is True and y[3]["both"] is True)))
        for row in (x, y):
            for k, i in (("history", 1), ("packet", 2), ("complete", 5)):
                groups[k][row[i]][row[4]] += 1
    summary = {}
    for k, group in groups.items():
        summary[k] = dict(groups=len(group), conflict=sum(len(v) > 1 for v in group.values()),
                          minimum=sum(sum(v.values())-max(v.values()) for v in group.values()))
    return dict(summary=counts, classes=summary, sites=scenes)


def examples(n):
    base = old(True, 6, 0)
    total = 2*n
    for tag, early, lag in (("peer_only", (1,), 0), ("both", (0, 1), 0),
                            ("edge", (total-1,), 10), ("none", (), 0)):
        bits = tuple(int(i in early) for i in range(total))
        cut = 16*(len(base)+2*total)
        for name in (*MODES, *DOUBLE):
            if name in DOUBLE:
                pre = double_prefix(base, bits, 0, lag, DOUBLE[name])
                stay, drop = [double_tail(len(pre), w, DOUBLE[name]) for w in (2, 0)]
            else:
                pre = base+middle(bits, 0, lag, name, 2, 6, 0)
                stay, drop = [end(len(pre), w, name) for w in (2, 0)]
            history = legacy(pre, cut)
            yield dict(scenario=tag, mode=name, cut=cut, prefix=pre, keep=stay, stop=drop,
                       local=history, handed=hand(history, separate=True), choice=decide(history, True))


def capture(n):
    data = dict(substitution=dict(earlier=warm(), study=run(n, True)), exactly_one=just_one(n),
                double=ambiguity(n), table=single_windows(), price=price())
    return data, list(examples(n))


if __name__ == "__main__":
    if sys.argv[1:] == ["dev"]:
        result, traces = capture(2)
        print(encode(dict(data=result, traces=traces)), end="")
    elif sys.argv[1:] == ["main"]:
        result, traces = capture(4)
        print(encode(result), end="")
        for trace in traces:
            sys.stderr.write(encode(trace))
    else:
        raise SystemExit("select dev or main")
