"""Round-robin repetition with exact dyadic readings and two folded calculations."""
from calendar_test import check_round, circle, run, start, step, table

SIZES = (4, 6, 8, 10, 12, 16, 32, 64, 128, 256, 512)
UNIT = 10 ** 12


def circle_time(n):
    q, m = n - 1, n // 2
    days = circle(n)
    check_round(days)
    x = start(n, q, m - 1)
    d = 1
    y = [1] + [0] * (m - 2) + [-1]
    # Killed walk, indexed by starting point, including both boundaries.
    surv = [0] + [1] * (m - 1) + [0]
    scale = 1
    hit = None
    first = None
    previous = 1
    for day in range(1, 4 * n * q + 1):
        if day > 1:
            y = [y[0] + y[1]] + [u + v for u, v in zip(y, y[2:])] + [y[-2] + y[-1]]
            surv = [0] + [u + v for u, v in zip(surv, surv[2:])] + [0]
            scale *= 2
        # Positive total in the folded process, versus survival probability.
        mass = sum(v for v in y if v > 0)
        assert mass == surv[m // 2]
        if day <= q:
            x, d = step(x, days[day - 1], d)
            assert d == 2 * mass
            z = [x[day - 1]] + [x[(day - 1 + j) % q] for j in range(1, m)]
            assert z == y
            if day == q:
                peak = max(map(abs, x))
                first = [d, peak, day]
                assert n * peak ** 2 <= 16 * 4 ** day
        if hit is None and 2 * mass <= scale:
            assert 4 * previous > scale
            hit = [day, (day + q - 1) // q, UNIT * 2 * previous // scale,
                   UNIT * mass // scale]
        if hit and first:
            return [n, *first, *hit]
        previous = mass
    raise AssertionError(("no half by 4n rounds", n))


def repeat_ten(records):
    output = []
    for source, record in zip(("circle", "ten"), (records[0], records[-1])):
        cal = tuple(tuple(map(int, word)) for word in record[-1].split("-"))
        check_round(cal)
        for mode in ("same", "alternate"):
            x, last, half = start(10, 0, 2), 1, None
            for r in range(1, 21):
                plan = cal[::-1] if mode == "alternate" and r % 2 == 0 else cal
                x, d = run(x, plan)
                assert d <= last * 512
                if r == 1:
                    assert d == int(record[1])
                if 2 * d <= 1 << (9 * r) and half is None:
                    half = r
                output.append([source, mode, r, d, max(map(abs, x)), 9 * r, half])
                last = d
    return output


def tables(records):
    return {
        "duration.csv": table("n d_num a_num power half_day half_round previous_scaled half_scaled",
                              (circle_time(n) for n in SIZES)),
        "repeat.csv": table("source mode round d_num a_num power first_half_round",
                            repeat_ten(records)),
    }
