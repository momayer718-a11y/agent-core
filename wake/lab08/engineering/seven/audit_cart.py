"""Replay by equalities between observations, without building cell tables."""

from collections import defaultdict
from functools import cache
from itertools import permutations, product

from audit_transfer import PAIRS, totals, verify_choice, wiring
from crosscheck import audit, check, same, table


METHODS = "link covered prev today ranklink permanent static keep now oracle".split()
SUBSETS = sorted((a, b) for a, b in PAIRS if a < b)
UNIT = (1 << len(SUBSETS)) - 1
ALL = (1 << 75) - 1


def construct(meters, wire, delay, dock, step):
    positions = tuple(int(k) for k in wire)
    other = sorted(set(range(4)) - set(positions))
    rides = [(x[positions[0]] + x[positions[1]], x[other[0]] + x[other[1]]) for x in meters]
    logs = []
    for i, days in enumerate(rides):
        source = rides[i - delay] if i >= delay else (0, 0)
        designated = min(source) if dock else max(source)
        s = source.index(designated)
        start = i * step + 16
        head = start - 6 if i <= 2 else start
        logs.append((head, start, head + days[s], start + max(days), *meters[i]))
    return tuple(logs)


def patterns(held):
    x = (2, 4, 5, 11) if held else (1, 3, 4, 8)
    y = (2, 7, 8, 11) if held else (1, 6, 7, 8)
    rotations = ("0132 1320 3201 2013 2310 3102 1023 0231" if held
                 else "0123 1230 2301 3012 3210 2103 1032 0321").split()
    early = sorted(permutations(2 * a for a in x))
    tours = {0: [], 24: early, -24: sorted(early, key=lambda a: early.index(a) * 5 % 24)}
    lags = [1, 2] if held else [1]
    for wire, first, pre, lag, dock, tempo, order in product(
            wiring(), range(2), tours, lags, range(2), range(2), rotations):
        positions = list(map(int, order))
        head = tuple(2 * x[k] + 1 for k in positions)
        scale, offset = (6, 3) if held else (4, 1)
        end = [tuple(scale * (x if j == "X" else y)[k] + offset for k in positions)
               for j in ["XYYXX", "XYXXX"][tempo]]
        inputs = [(10,) * 4] * 12 + tours[pre] + [head] * 3 + end
        meta = dict(wire=wire, first=first, prefix=pre, lag=lag, dock=dock, tempo=tempo, order=order)
        yield meta, construct(inputs, wire, lag, dock, 233 if held else 181)


@cache
def compare_sums(x):
    a = totals(x)
    return tuple((a[s] < a[t]) - (a[s] > a[t]) for s, t in SUBSETS)


@cache
def equal(x, y):
    return sum(1 << j for j, (a, b) in enumerate(zip(compare_sums(x), compare_sums(y))) if a == b)


@cache
def coincide(x, y):
    now = equal(x[0], y[0])
    return sum((now & equal(s, t)) << (j * 25) for j, (s, t) in enumerate(zip(x[1:], y[1:])))


def context(xs, i, rule):
    if rule == "today":
        return xs[i], xs[i]
    return tuple(xs[i - j] for j in range(2 if rule == "prev" else 4))


def evidence(query, history):
    # A comparison binds conflicting past outcomes if and only if
    # two observations with opposite outcomes have identical signs.
    yes = no = 0
    for q, quick in history:
        mask = coincide(query, q)
        if quick:
            yes |= mask
        else:
            no |= mask
    return yes, no


def survivors(history, allowed=ALL):
    for i, (q, quick) in enumerate(history):
        for prior, y in history[:i]:
            if quick != y:
                allowed &= ~coincide(q, prior)
    return allowed


def status(live, yes, no, n, quick, loose=False):
    if quick == n or quick == 0:
        return "one"
    if live == 0:
        return "none"
    supported = live & (yes | no)
    if not supported or (not loose and live != supported):
        return "open"
    if supported & yes and supported & no:
        return "split"
    return "slow" if supported & no else "free"


def alternate(query, history, answer, allowed=ALL):
    def run(rows):
        yes, no = evidence(query, rows)
        ok = survivors(rows, allowed)
        return int(status(ok, yes, no, len(rows), sum(k for _, k in rows)) != "free")
    flips = 0
    blocked = [0] * len(history)
    # Each conflicting pair blocks every deletion except its endpoints.
    earlier = [0] * (len(history) + 1)
    later = [0] * (len(history) + 1)
    for j, (a, quick) in enumerate(history):
        for k, (b, prior) in enumerate(history[:j]):
            if quick != prior:
                common = coincide(a, b)
                if common:
                    earlier[k] |= common
                    later[j] |= common
                    for pos in range(k + 1, j):
                        blocked[pos] |= common
    for i in range(len(history) - 2, -1, -1):
        earlier[i] |= earlier[i + 1]
    left = 0
    for i in range(len(history)):
        blocked[i] |= left | earlier[i + 1]
        left |= later[i]
        cut = history[:i] + history[i + 1:]
        h, s = evidence(query, cut)
        val = status(allowed & ~blocked[i], h, s, len(cut), sum(k for _, k in cut))
        if int(val != "free") != answer:
            flips |= 1 << i
    labels = [b for _, b in history]
    swap = ""
    if len(set(labels)) > 1:
        j = labels.index(not labels[0])
        swap = run([(old, value ^ (i == 0 or i == j)) for i, (old, value) in enumerate(history)])
    shift = run([(old, labels[i - 1]) for i, (old, _) in enumerate(history)])
    return dict(flips=format(flips, "x"), empty=run([]), shift=shift, swap=swap)


@cache
def details(hist, query, answer):
    live = survivors(hist)
    yes, no = evidence(query, hist)
    quick = sum(y for _, y in hist)
    facts = dict(records=len(hist), quick=quick,
                 live=live.bit_count(), yes=(live & yes).bit_count(),
                 reason=status(live, yes, no, len(hist), quick), wait=answer)
    facts.update(alternate(query, hist, answer))
    groups = {}
    for j in range(3):
        mask = UNIT << (j * 25)
        keep = live & mask
        for key, vote in (("live", keep), ("yes", yes), ("no", no), ("empty", ~(yes | no))):
            groups[key + str(j + 1)] = (keep & vote).bit_count()
        other = status(live & ~mask, yes, no, len(hist), quick)
        groups["drop" + str(j + 1)] = int(other != "free")
    return facts, groups


def information(i, pos, hist, query, answer, edits, windows):
    facts, groups = details(tuple(hist), query, answer)
    same(next(edits), dict(id=i, pos=pos, **facts), "old votes")
    same(next(windows), dict(id=i, pos=pos, **groups), "distance votes")


def verify_reader(i, meta, rule, actual, wanted, edits, windows, check_truth=True):
    if rule in ("static", "keep", "now", "oracle"):
        verify_choice(i, meta, rule, actual, wanted, edits)
        return
    xs = [tuple(sorted(x).index(v) + 1 for v in x) if rule == "ranklink" else x
          for x, _, _ in actual]
    a = sum(1 << int(k) for k in meta["wire"])
    real = (meta["lag"] - 1) * 25 + SUBSETS.index(tuple(sorted([a, 15 - a])))
    viable = UNIT if rule in ("prev", "today") else ALL
    work = []
    history = []
    active = fixed = False
    for j, (_, w, duration) in enumerate(actual):
        best = min(work) if work else None
        work.append(duration)
        vote = 0
        if active:
            key = context(xs, j, rule)
            h, s = evidence(key, history)
            st = status(viable, h, s, len(history), sum(v for _, v in history), rule == "covered")
            fixed |= st == "free" and rule == "permanent"
            vote = int(st != "free" and not fixed)
            if rule == "link" and j >= len(xs) - 5:
                information(i, j - len(xs) + 5, history, key, vote, edits, windows)
            if w:
                is_fast = best == duration
                viable &= ~(s if is_fast else h)
                history.append((key, is_fast))
        elif best is not None and duration > best + 1:
            active = True
        check(w == vote, ("replay", i, j, rule))
        if rule == "link" and check_truth:
            check(viable & (1 << real), ("missing real comparison", i, j))


class Opposites:
    def __init__(self):
        self.rows = defaultdict(lambda: defaultdict(list))

    def add(self, i, name, observations, wanted):
        for pos in range(5):
            stop = len(observations) - 5 + pos
            x = observations[stop][0]
            key = x if name == "now" else (*observations[:stop], x)
            self.rows[name, pos][key].append((i, wanted[stop]))

    def verify(self, data, tag):
        for r in table(data, tag, "aliases"):
            groups = self.rows.pop((r["view"], int(r["pos"])))
            mixed = []
            n = 0
            for values in groups.values():
                n += len(values)
                wait = [i for i, b in values if b]
                quick = [i for i, b in values if not b]
                if wait and quick:
                    mixed.append((min(wait), min(quick), len(values), min(len(wait), len(quick))))
            first = min(mixed, key=lambda t: min(t[:2]), default=("", ""))
            same(r, dict(rows=n, groups=len(groups), mixed=len(mixed),
                         affected=sum(t[2] for t in mixed), errors=sum(t[3] for t in mixed),
                         wait_id=first[0], free_id=first[1]), "alias bound")
        check(not self.rows, "unaccounted groups")


def review(data, held=False):
    tag = "cross" if held else "ride"
    windows = iter(table(data, tag, "windows"))
    counter = Opposites()

    def test(i, meta, rule, actual, wanted, edits):
        verify_reader(i, meta, rule, actual, wanted, edits, windows)
        if rule in ("now", "link", "keep"):
            counter.add(i, rule, actual, wanted)

    report = audit(data, tag, patterns(held), METHODS, test)
    counter.verify(data, tag)
    check(next(windows, None) is None, "extra distances")
    details.cache_clear()
    coincide.cache_clear()
    return report
