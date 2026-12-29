"""Two calendars differing only in two slots. All arithmetic is integral."""
from calendar_test import check_round, circle, paired, start, table

SCALES = (2, 4, 8, 16, 32, 64, 128, 256)
UNIT = 10 ** 12


def coordinates(m):
    """Seat in one group's circle -> index within that group."""
    last = m - 2
    where = [None] * m
    where[-1], where[last] = 0, m - 1
    for j in range(1, m // 2):
        where[(last + j) % (m - 1)] = j
        where[(last - j) % (m - 1)] = m - 1 - j
    assert sorted(where) == list(range(m))
    return where


def full(dates):
    """Explicit calendars for the checks with at most 128 people."""
    m = len(dates)
    names = coordinates(m)
    days = []
    for row in circle(m):
        edges = []
        for i, j in enumerate(row):
            if i < j:
                a, b = names[i], names[j]
                edges.append((a, b))
                edges.append((m + (a + m // 2) % m, m + (b + m // 2) % m))
        days.append(paired(2 * m, edges))
    for t in dates:
        days.append(paired(2 * m, [(i, m + (i + t) % m) for i in range(m)]))
    check_round(days)
    return days


def calendars(h, lag):
    m = 8 * h
    if lag == 0:
        prefix = [(1 << b) - 1 for b in range(h.bit_length())] + [2 * h, 3 * h - 1]
        u, v = 2 * h, 5 * h - 1
    else:
        half = 4 * h
        a = half >> lag
        prefix = [(1 << b) - 1 for b in range(half.bit_length())] + [half - 1 + a]
        u, v = 2 * a - 1, half - 1 + a
    used = set(prefix)
    reverse = [(prefix[-1] - i) % m for i in range(1, m)]
    before = prefix + [t for t in reverse if t not in used]
    left, right = before.index(u), before.index(v)
    after = before.copy()
    after[left], after[right] = after[right], after[left]
    assert sorted(after) == sorted(before) == list(range(m))
    assert [i for i in range(m) if after[i] != before[i]] == [left, right]
    assert left > 0 and right - left == (lag or 6 * h - h.bit_length())
    return before, after, m + left, m + right


def internal(m):
    # Unit quantity at the outside seat. End in pairs j and -1-j.
    y = [1] + [0] * (m // 2 - 1)
    for _ in range(m - 2):
        y = [y[0] + y[1]] + [a + b for a, b in zip(y, y[2:])] + [y[-2] + y[-1]]
    p = y + y[::-1]
    assert sum(p) == 1 << (m - 1)
    return p


def advance(y, jump):
    j = jump % len(y)
    return [a + b for a, b in zip(y, y[j:] + y[:j])]


def simulate(p, dates, changed, collect):
    m = len(p)
    assert dates[0] == 0
    # Pair totals just after date zero, denominator 2 ** (m-1).
    y = [x - p[(j + m // 2) % m] for j, x in enumerate(p)]
    impulse = [1] + [0] * (m - 1)
    zero = flat = 0
    trace = []
    for i, t in enumerate(dates):
        day = m + i
        if i:
            jump = t - dates[i - 1]
            if not zero:
                y = advance(y, jump)
            if changed and not flat:
                impulse = advance(impulse, jump)
                if impulse.count(impulse[0]) == m:
                    assert impulse[0] * m == 1 << i
                    flat = day
        if not zero and not any(y):
            zero = day
        if collect:
            d = sum(v for v in y if v > 0)
            a = max(map(abs, y))
            trace.append((day, t, (d * UNIT) >> (day - 1), (a * UNIT) >> day))
    assert sum(y) == 0
    return sum(v for v in y if v > 0), zero, flat, trace


def direct(before, after, old, new, first_zero, second):
    n = 2 * len(before)
    original, edited = full(before), full(after)
    assert sorted(original) == sorted(edited)
    assert sum(a != b for a, b in zip(original, edited)) == 2
    for plan, expected in ((original, old), (edited, new)):
        x = start(n, 0, 3 * n // 4)
        hit = 0
        for day, row in enumerate(plan, 1):
            x = [x[i] + x[j] for i, j in enumerate(row)]
            if not hit and not any(x):
                hit = day
        assert sum(v for v in x if v > 0) == 2 * expected
        if plan is edited:
            assert hit == first_zero
        else:
            assert hit == 0 or expected == 0
    # All basis vectors. Uniform columns imply cancellation for every source pair.
    for a in range(n):
        x = [int(i == a) for i in range(n)]
        for day, row in enumerate(edited, 1):
            x = [x[i] + x[j] for i, j in enumerate(row)]
            if day in (second, n - 1):
                assert len(set(x)) == 1 and sum(x) == 1 << day
    return n


def tables(progress=None):
    rows, history = [], []
    for h in SCALES:
        n, m = 16 * h, 8 * h
        p = internal(m)
        for lag in range((m // 2).bit_length()):
            before, after, first, second = calendars(h, lag)
            collect = n == 4096 and lag == 0
            old, z0, _, left = simulate(p, before, False, collect)
            new, z1, flat, right = simulate(p, after, True, collect)
            prior, later = m + before.index(m // 2), m + after.index(m // 2)
            basis = direct(before, after, old, new, z1, second) if n <= 128 else 0
            rows.append([n, "fixed" if lag else "far", second - first, first, second,
                         prior, later, old, new, n - 2, z0, z1, flat, basis])
            for a, b in zip(left, right):
                assert a[0] == b[0]
                history.append([*a, *b[1:]])
            if progress:
                progress(rows[-1])
    return {
        "swap.csv": table("n family gap first second meeting_before meeting_after "
                          "old_num new_num power old_zero new_zero flat_day direct_basis", rows),
        "swap_history.csv": table("day old_date old_d old_a new_date new_d new_a", history),
    }
