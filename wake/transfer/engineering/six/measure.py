"""Read physical records only after completion. Positive differences cost time."""

from collections import Counter, defaultdict, namedtuple
import csv
from io import StringIO

from crossings import LIMIT, PARTIES, START, STOP, TIME, WAIT


Change = namedtuple("Change", "total worst late faster equal slower")


def changes(old, new, begin=START, end=STOP):
    before = zip(*(TIME[x] for x in old[begin:end]))
    after = zip(*(TIME[x] for x in new[begin:end]))
    return tuple(compare(u, v, limit) for u, v, limit in zip(before, after, LIMIT, strict=True))


def compare(u, v, limit):
    fast = slow = late = 0
    for a, b in zip(u, v, strict=True):
        fast += b < a
        slow += b > a
        late += (b > limit) - (a > limit)
    return Change(sum(v)-sum(u), max(v)-max(u), late, fast, len(u)-fast-slow, slow)


def harm(c):
    return c.total > 0 or c.worst > 0 or c.late > 0


def gain(c):
    return c.total < 0 and not harm(c)


def total(change):
    return sum(c.total for c in change)


def suitable(change):
    return gain(change[0]) and not harm(change[1])


def chance(h):
    if START <= h < STOP-1:
        return "live"
    return "last" if h == STOP-1 else "absent"


def strata(case):
    when = chance(case.h)
    kind = ("needed" if "1" not in case.b else
            "clear" if "0" not in case.b else "mixed")
    return ("all", when, kind, kind + "." + when, "b" + case.b,
            "b" + case.b + "." + when, "h%02d" % case.h,
            "b%s.h%02d" % (case.b, case.h))


def markers(case, traces, lk, warm):
    keep, local = traces["K"], traces["L"]
    early = case.h
    live = chance(early) == "live"
    act = live and not WAIT[local[early+1]][0]
    miss = act and bool(local[early+1] & 64)
    recovered = miss and early+2 < STOP and bool(WAIT[local[early+2]][0])
    valid = act and suitable(lk)
    loss = any(map(harm, lk[2:]))
    plus = any(map(gain, lk[2:]))
    ab_clean = not any(c.slower for c in lk[:2])
    net = total(lk)
    return dict(n=1, ready=WAIT[keep[START]][0],
                old_both_totals=all(c.total < 0 for c in warm[:2]),
                old_both_gain=all(map(gain, warm[:2])),
                live=live, early_tie=live and bool(keep[early] & 64),
                early_free=live and not (keep[early] & 64),
                mask_identical=keep == traces["M"],
                swap_flip=live and WAIT[local[early+1]][0] != WAIT[traces["X"][early+1]][0],
                act=act, miss=miss, next_recover=recovered,
                miss_last=miss and early+2 == STOP,
                regain=act and any(WAIT[x][0] for x in local[early+2:]),
                valid=valid, harmed=valid and loss, helped=valid and plus,
                harm_and_help=valid and loss and plus,
                net_up=valid and net > 0, net_tie=valid and net == 0,
                net_down=valid and net < 0,
                clean_ab=valid and ab_clean, clean_ab_hurt=valid and ab_clean and loss,
                clean_all=valid and not any(c.slower for c in lk),
                hurt_1=valid and sum(map(harm, lk[2:])) == 1,
                hurt_2=valid and sum(map(harm, lk[2:])) == 2,
                hurt_3=valid and all(map(harm, lk[2:])),
                hurt_C=valid and harm(lk[2]), hurt_D=valid and harm(lk[3]),
                hurt_E=valid and harm(lk[4]),
                time_C=valid and lk[2].total > 0, time_D=valid and lk[3].total > 0,
                time_E=valid and lk[4].total > 0,
                time_all=valid and all(c.total > 0 for c in lk[2:]),
                all_up=valid and net > 0 and all(c.total > 0 for c in lk[2:]))


def flags_line(counts):
    rows = [["scope", *counts["all"].keys()]]
    for key in sorted(counts):
        rows.append([key, *[counts[key][k] for k in counts["all"]]])
    return encode(rows)


class Audit:
    """Per-party, per-window comparisons. A job count is distinct from a case count."""

    def __init__(self):
        self.stats = defaultdict(Counter)

    def record(self, label, change, scopes):
        for party, row in zip(PARTIES, change, strict=True):
            summary = dict(n=1, better=gain(row), harmed=harm(row),
                           unchanged=row[:3] == (0, 0, 0),
                           total_up=row.total > 0, total_down=row.total < 0,
                           worst_up=row.worst > 0, worst_down=row.worst < 0,
                           late_up=row.late > 0, late_down=row.late < 0,
                           **row._asdict())
            for scope in scopes:
                self.stats[label, scope, party].update(summary)

    def export(self):
        fields = list(next(iter(self.stats.values())).keys())
        rows = [["contrast", "scope", "party", *fields]]
        for k in sorted(self.stats):
            rows.append([*k, *[self.stats[k][f] for f in fields]])
        return encode(rows)


def encode(rows):
    out = StringIO()
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue().encode("ascii")
