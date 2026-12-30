"""Output utilities and side-by-side accounting. The controller never reads this module."""

from collections import Counter
from csv import writer
from functools import lru_cache
from io import StringIO
import json

from world import unpack

SCORES = ("runs betterW betterP both onlyW onlyP betterW_sameP cleanW cleanBoth "
          "hurtW hurtP harmed slower flat net_up net_hurt transfer saved lost "
          "fastW fastP slowW slowP wait queue service "
          "totalW totalP worstW worstP lateW lateP baseW baseP net").split()


def csv_text(columns, rows):
    buf = StringIO()
    w = writer(buf, lineterminator="\n")
    fields = columns.split() if isinstance(columns, str) else columns
    w.writerow(fields)
    for row in rows:
        assert len(row) == len(fields)
        w.writerow(row)
    return buf.getvalue()


def summary(columns, measures, totals):
    return csv_text(columns.split()+list(measures),
                    [[*k, *(v[m] for m in measures)] for k, v in sorted(totals.items())])


def readable(obj):
    return json.dumps(obj, indent=2, sort_keys=True)+"\n"


def cost(values):
    return sum(values), max(values), sum(d > 2 for d in values)


@lru_cache(maxsize=32768)
def bill(word):
    items = unpack(word)
    w = tuple(t+d for t, d, _ in items)
    p = tuple(d for _, _, d in items)
    return w, p, cost(w), cost(p), sum(t for t, _, _ in items)


@lru_cache(maxsize=32768)
def score(baseline, candidate):
    was, peer, b, bp, _ = bill(baseline)
    now, other, t, tp, waited = bill(candidate)
    def changes(x, y):
        return [new-old for old, new in zip(x, y, strict=True)]
    dw, dp = changes(was, now), changes(peer, other)
    good = lambda a, z: z[0] < a[0] and z[1] <= a[1] and z[2] <= a[2]
    bad = lambda a, z: any(u < v for u, v in zip(a, z, strict=True))
    bw, bo, hw, hp = good(b, t), good(bp, tp), bad(b, t), bad(bp, tp)
    saved = -sum(x for x in dw+dp if x < 0)
    lost = sum(x for x in dw+dp if x > 0)
    net = saved-lost
    service = len(candidate)*2
    queue = t[0]+tp[0]-service-waited
    assert net == b[0]+bp[0]-t[0]-tp[0] and queue >= 0
    vals = [1, bw, bo, bw and bo, bw and not bo, bo and not bw,
            bw and peer == other, bw and not lost, bw and bo and not lost,
            hw, hp, hw or hp, lost > 0, lost == 0 and saved == 0,
            net > 0, net > 0 and (hw or hp), net == 0 and b[0] != t[0], saved, lost,
            sum(x < 0 for x in dw), sum(x < 0 for x in dp),
            sum(x > 0 for x in dw), sum(x > 0 for x in dp),
            waited, queue, service, t[0], tp[0], t[1], tp[1], t[2], tp[2], b[0], bp[0], net]
    return Counter(dict(zip(SCORES, vals, strict=True)))


def put(table, key, baseline, trial):
    table[key].update(score(baseline, trial))


def bucket(case):
    w, p = case.words()
    pw, pp = (case.pb, case.pa) if case.lead == 0 else (case.pa, case.pb)
    if not pw:
        return "no_advance"
    if not pp:
        return "solo"
    if pw % pp:
        return "nonmultiple"
    if (w.index("1")-p.index("1")) % pp:
        return "offset"
    return "covered"


def first_difference(a, b):
    return next((i for i, (x, y) in enumerate(zip(a, b, strict=True)) if x != y), -1)


def moves(text):
    return [t for t, _, _ in unpack(text)]


def departures(text):
    return [i for i, (a, b) in enumerate(zip(moves(text), moves(text)[1:]), 1)
            if a and not b]


def recoveries(text):
    return [i for i, (a, b) in enumerate(zip(moves(text), moves(text)[1:]), 1)
            if i > 2 and b and not a]
