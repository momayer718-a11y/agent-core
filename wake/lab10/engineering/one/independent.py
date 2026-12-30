"""Independent raw-row and aggregate checks. No imports of the forward programs."""

import csv
import itertools
from collections import defaultdict, deque
from pathlib import Path

BITS = (1, 2, 4, 8)


def label(mask):
    return "".join(chr(65 + n) for n in range(4) if mask >> n & 1) or "-"


def equal(got, wanted, where):
    if got != wanted:
        raise ValueError((where, "actual", got, "expected", wanted))


def expect_row(reader, values, where):
    equal(next(reader, None), [str(x) for x in values], where)


def dates(periods, capacity):
    """Absolute due dates and a rotating waiting list, using one bit per hopper."""
    order = deque(BITS)
    due = dict.fromkeys(BITS, 0)
    history = {}
    waves = []
    waiting = 0
    while True:
        t = len(waves)
        key = (order[0], waves[-1] if waves else 0, *(max(0, due[b] - t) for b in BITS))
        if key in history:
            return waves, history[key], waiting
        if t >= 64 * periods[0] * periods[1] * periods[2] * periods[3]:
            raise ValueError(("no recurrence", periods, capacity))
        history[key] = t
        used = 0
        last = None
        for b in order:
            if due[b] <= t:
                if used.bit_count() < capacity:
                    used |= b
                    last = b
                    due[b] = t + periods[b.bit_length() - 1]
                else:
                    waiting += 1
        if last is not None:
            order.rotate(-order.index(last) - 1)
        waves.append(used)


def indexes(waves):
    """A bit in a column stands for a tick. OR joins columns of proposed routes."""
    by_hopper = {b: sum(1 << t for t, w in enumerate(waves) if w & b) for b in BITS}
    by_batch = defaultdict(int)
    for t, wave in enumerate(waves):
        by_batch[wave] |= 1 << t
    today = {0: 0}
    later = {}
    inverse = defaultdict(set)
    for m in range(1, 16):
        bit = m & -m
        today[m] = today[m ^ bit] | by_hopper[bit]
        later[m] = (today[m] << 1) % (1 << len(waves))
        inverse[0, today[m]].add(m)
        inverse[1, later[m]].add(m)
    return by_hopper, by_batch, (today, later), inverse


def candidates(columns, batches, hits, drop_idle):
    """Compare every pair of present batch masks at Hamming distance one."""
    co = sum(b for b in BITS if columns[b] & hits)
    up = down = mixed = 0
    marks = {}
    for batch, ticks in batches.items():
        if drop_idle and not batch:
            continue
        overlap = ticks & hits
        marks[batch] = 0 if not overlap else (1 if overlap == ticks else 2)
    for low, high in itertools.combinations(sorted(marks), 2):
        bit = low ^ high
        if bit not in BITS or not bit & co:
            continue
        pair = marks[low], marks[high]
        if 2 in pair:
            mixed |= bit
        elif pair == (0, 1):
            up |= bit
        elif pair == (1, 0):
            down |= bit
    return co, up & ~(down | mixed), up, down, mixed


def family(groups):
    union, common = 0, 15 if groups else 0
    for mask in groups:
        common &= mask
        union |= mask
    return len(groups), common, union


def display(groups):
    return "|".join(sorted(map(label, groups))) or "-"


def eliminate(waves, hits):
    """A posterior check of immediate routing by excluding all quiet discharges.

    Only the subset model in this experiment supports this inference. A
    functional input can be read without a visible change in general.
    """
    positives = set()
    negatives = set()
    allowed = 15
    for t, batch in enumerate(waves):
        if (hits >> t) & 1:
            positives.add(batch)
        else:
            negatives.add(batch)
            allowed &= ~batch
    if not positives:
        return allowed if allowed.bit_count() == 1 else 0, allowed, 0
    forced = easy = 0
    for batch in positives:
        left = batch & allowed
        if not left:
            return 0, 0, 0
        if left.bit_count() == 1:
            forced |= left
            others = batch ^ left
            if not others or any((others & mask) == others for mask in negatives):
                easy |= left
    return forced, allowed, forced & ~easy


def audit_raw():
    decisions, solutions, twin = defaultdict(list), defaultdict(list), {}
    coincidences = extra = combined_only = 0
    with Path("schedules.csv").open() as source:
        sched = csv.reader(source)
        next(sched)
        for capacity in range(1, 5):
            q = str(capacity)
            with Path(f"worlds{q}.csv").open() as tables:
                data = csv.reader(tables)
                next(data)
                worlds = 0
                for periods in itertools.product(range(2, 7), repeat=4):
                    code = "".join(map(str, periods))
                    waves, start, waiting = dates(periods, capacity)
                    n = len(waves)
                    cols, batches, forward, inverse = indexes(waves)
                    if not all(c >> start for c in cols.values()):
                        raise ValueError("a hopper never discharges on the cycle")
                    expect_row(sched, [code, q, start, n - start, n, waves.count(0), waiting,
                                       *(c.bit_count() for c in cols.values()),
                                       "|".join(map(label, waves))], (code, q))
                    for lag in (0, 1):
                        for actual in sorted(range(1, 16), key=label):
                            hits = forward[lag][actual]
                            flags = "".join("x" if hits >> pos & 1 else "." for pos in range(n))
                            full = candidates(cols, batches, hits, False)
                            busy = candidates(cols, batches, hits, True)
                            now, late = inverse[0, hits], inverse[1, hits]
                            combined = now | late
                            fields = [code, q, lag, label(actual), flags, *map(label, full),
                                      *map(label, busy), display(now), display(late)]
                            for group in (now, combined):
                                count, must, may = family(group)
                                fields.extend([count, label(must), label(may)])
                            expect_row(data, fields, (code, q, lag, actual))
                            worlds += 1
                            must, may, joint = eliminate(waves, hits)
                            equal((must, may), family(now)[1:], "quiet discharge proof")
                            if lag == 0:
                                if full[1] & ~must:
                                    raise ValueError("a strict edge outside the intersection")
                                extra += (must & ~full[1]).bit_count()
                                combined_only += joint.bit_count()
                                if full[1] & ~actual or actual & ~full[0]:
                                    raise ValueError(("unexpected instantaneous edge", fields))
                                coincidences += full[1] == actual and len(now) > 1
                            if q == "1" and code == "5555":
                                if (lag, actual) in ((1, 1), (0, 2)):
                                    twin[lag] = (flags, full, display(now), display(late))
                                if not lag:
                                    equal(full[1], actual, "single service with idle")
                            if not lag and ((q == "1" and code == "4444")
                                            or (q in "24" and code == "5555")):
                                equal(full[1], 0, "missing contrast")
                            for rule, result in (("co", full[0]), ("strict", full[1]),
                                                 ("busy_co", busy[0]), ("busy_strict", busy[1])):
                                decisions[q, str(lag), rule].append((actual, result))
                            for model, group in (("now", now), ("both", combined)):
                                count, forced, _ = family(group)
                                solutions[q, str(lag), model].append((actual, full[1], count, forced))
                equal(next(data, None), None, "extra worlds")
                equal(worlds, 18750, "worlds per capacity")
                print("independent schedules and worlds", q, worlds, flush=True)
        equal(next(sched, None), None, "extra schedules")
    equal(twin[0], twin[1], "same readings for different sources")
    equal(twin[0], (".x....x.", (2, 2, 2, 0, 0), "B", "A"), "specific twin")
    equal(coincidences, 1893, "correct by coincidence")
    equal((extra, combined_only), (11498, 162), "post hoc forced edges")
    return decisions, solutions


def score(rows):
    true = sum((a & b).bit_count() for a, b in rows)
    found = sum(b.bit_count() for _, b in rows)
    wired = sum(a.bit_count() for a, _ in rows)
    return [len(rows), wired, true, found - true, wired - true, sum(a == b for a, b in rows),
            sum(b == 0 for _, b in rows), sum((a | b) != a for a, b in rows),
            sum((a | b) != b for a, b in rows), sum(b != 0 and not (a & b) for a, b in rows)]


def resolution(rows):
    unique = [(a, s, f) for a, s, n, f in rows if n == 1]
    good = [(a, s) for a, s, f in unique if a == f]
    zero = sum(not n for _, _, n, _ in rows)
    return [len(rows), zero, len(unique), len(rows) - zero - len(unique), len(good),
            len(unique) - len(good), sum((a & f).bit_count() for a, _, _, f in rows),
            sum((f & ~a).bit_count() for a, _, _, f in rows), sum(a != s for a, s in good)]


def aggregates(name, raw, totals):
    expected = {}
    for q, lag, rule in raw:
        expected[q, lag, rule] = totals(raw[q, lag, rule])
        if q == "1":
            joined = [v for k in "1234" for v in raw[k, lag, rule]]
            expected["all", lag, rule] = totals(joined)
    read_summary(name, expected)


def read_summary(name, expected):
    with Path(name + ".csv").open() as f:
        reader = csv.reader(f)
        next(reader)
        for line in reader:
            key = tuple(line[:3])
            equal([int(v) for v in line[3:]], expected.pop(key), key)
        equal(expected, {}, name)


def compare(left, right):
    equal([a for a, _ in left], [a for a, _ in right], "pair alignment")
    x = {i for i, (a, b) in enumerate(left) if a == b}
    y = {i for i, (a, b) in enumerate(right) if a == b}
    return [len(left), len(x), len(y), len(y - x), len(x - y), len(x & y), len(left) - len(x | y)]


def check():
    choices, answers = audit_raw()
    aggregates("scores", choices, score)
    aggregates("fits", answers, resolution)
    expected = {}
    for (q, lag, rule), rows in choices.items():
        if q != "1":
            k = str(int(q) - 1)
            expected[f"q{q}_to_q{k}", lag, rule] = compare(rows, choices[k, lag, rule])
        if rule in ("co", "strict"):
            expected[f"q{q}_drop_idle", lag, rule] = compare(rows, choices[q, lag, "busy_" + rule])
    read_summary("pairs", expected)
    print("independent summaries and paired transitions verified", flush=True)


if __name__ == "__main__":
    check()
