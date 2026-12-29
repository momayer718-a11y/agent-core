"""Replay the swap data on individual seats and certify mixing by gap sizes."""
from functools import cache
from itertools import chain

UNIT = 10 ** 12


@cache
def seats(m):
    # Direct, in-place updates on disjoint physical pairs. The outside person is last.
    a = [0] * (m - 1) + [1]
    for t in range(m - 1):
        a[-1] = a[t] = a[-1] + a[t]
        for j in range(1, m // 2):
            left, right = (t - j) % (m - 1), (t + j) % (m - 1)
            a[left] = a[right] = a[left] + a[right]
    assert sum(a) == 1 << (m - 1)
    # In the last circle matching the positive-direction neighbor of the center is seat 0.
    return tuple(a[-1:] + a[:-1])


def day_lists(n, far, d):
    h, m, half = n // 16, n // 2, n // 4
    cap = h if far else half
    seq = [0]
    while seq[-1] + 1 < cap:
        seq.append(2 * seq[-1] + 1)
    if far:
        seq += [2 * h, 3 * h - 1]
        u, v = 2 * h, 5 * h - 1
    else:
        step = half // 2 ** d
        seq.append(half + step - 1)
        u, v = 2 * step - 1, half + step - 1
    left = set(range(m)).difference(seq)
    seq.extend(sorted(left, key=lambda t, base=seq[-1]: (base - t) % m))
    other = [v if t == u else u if t == v else t for t in seq]
    assert sorted(seq) == sorted(other) == list(range(m))
    changes = [i for i, (a, b) in enumerate(zip(seq, other), m) if a != b]
    assert len(changes) == 2 and changes[1] - changes[0] == d
    return seq, other, changes


def flat_day(order):
    # Every power-of-two scale must occur as the exact power dividing some gap.
    m = len(order)
    required = {1 << j for j in range(m.bit_length() - 1)}
    for day, (a, b) in enumerate(zip(order, order[1:]), m + 1):
        jump = abs(b - a)
        required.discard(jump & -jump)
        if not required:
            return day
    return 0


def replay(rows, history):
    """Input rows are dictionaries of strings. Return the far-case plot profiles."""
    cases = [(16 * h, k) for h in (2, 4, 8, 16, 32, 64, 128, 256)
             for k in range((4 * h).bit_length())]
    assert cases == [(int(r["n"]), int(r["gap"]) if r["family"] == "fixed" else 0) for r in rows]
    assert len(history) == 2048
    profiles = {}
    for row in rows:
        n, far, d = int(row["n"]), row["family"] == "far", int(row["gap"])
        m, half = n // 2, n // 4
        original, edited, changes = day_lists(n, far, d)
        assert changes == [int(row["first"]), int(row["second"])]
        assert flat_day(edited) == int(row["flat_day"]) <= changes[1]
        assert flat_day(edited) and not flat_day(original)
        assert int(row["power"]) == n - 2
        assert int(row["direct_basis"]) == (n if n <= 128 else 0)
        if far:
            assert original.index(half) == edited.index(half)
        for cal, name, suffix in ((original, "old", "before"), (edited, "new", "after")):
            assert m + cal.index(half) == int(row["meeting_" + suffix])
            a = list(seats(m))
            b = [-v for v in a[half:] + a[:half]]
            zero = 0
            for day, t in enumerate(cal, m):
                if not zero:
                    # For A at j, take the current value of B at j+t.
                    # Both then receive the same sum at twice the denominator.
                    a = [x + y for x, y in zip(a, b[t:] + b[:t])]
                    b = a[-t:] + a[:-t]
                    if not any(a):
                        zero = day
                if n == 4096 and far:
                    h = history[day - m]
                    assert int(h["day"]) == day and int(h[name + "_date"]) == t
                    positive = sum(z for z in chain(a, b) if z > 0)
                    peak = max(map(abs, chain(a, b)))
                    assert int(h[name + "_d"]) == (positive * UNIT) // 2 ** day
                    assert int(h[name + "_a"]) == (peak * UNIT) // 2 ** day
                    if day in (2056, 2057, 4095):
                        profiles[name, day] = tuple(a)
            assert sum(a) == sum(b) == 0
            assert zero == int(row[name + "_zero"]) == (changes[0] if name == "new" else 0)
            total = sum(abs(v) for v in chain(a, b))
            num = int(row[name + "_num"])
            assert total == 4 * num
            if name == "old":
                if not far:
                    assert (num << d) <= ((1 << d) - 1) << (n - 2)
                elif n == 4096:
                    assert num * 1000 >= 999 << (n - 2)
    return profiles
