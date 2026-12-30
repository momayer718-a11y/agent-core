"""A second account by first sightings, last effective mark and a six-row table."""

from random import Random


def check(day, w, m, rows, c, seed, p):
    rng = Random(seed)

    # reproduce randrange(16) by rejection from 5 bits
    def draw():
        n = rng.getrandbits(5)
        while n > 15:
            n = rng.getrandbits(5)
        return n

    assert list(day) == [4 + 2 * (draw() < p) for _ in range(64)]
    e = [i for i, x in enumerate(day) if x == 4]
    l = [i for i, x in enumerate(day) if x == 6]
    late = l[0] if l else 64
    valid = {i for i in e[1:] if i > late}

    def plate():
        if w == "long":
            return set()
        if w == "clash":
            return valid
        return {i for i in valid if i - 1 in l or i == e[1]}

    if m == "shift":
        holes = plate()
        delayed = {i for j, i in enumerate(e) if e[j - 1] in holes}
    elif m == "queue":
        delayed = valid
    elif m == "only_direct":
        delayed = valid if w != "long" else set()
    elif m == "sleeve":
        delayed = set(e)
    elif m == "erase":
        late = l[1] if len(l) > 1 else 64
        delayed = {i for i in plate() if i > late}
        if w == "linked" and e[1:] and e[1] < late:
            delayed = {i for i in valid if i > late and i - 1 in l}
    elif m == "plate":
        delayed = plate()
    else:
        delayed = set()
    expected = []
    for i in range(64):
        if i in l:
            expected.append((6, 6, 8, 10, 4, 8) if w == "long" else (6, 6, 6, 8, 4, 6))
        elif i in delayed:
            expected.append((4, 6, 6, 9, 4, 6) if w == "clash" else (4, 6, 8, 11, 4, 8))
        else:
            expected.append(
                (4, 4, 8, 10, 6, 8) if w == "clash" else (4, 4, 8, 10, 4, 8)
            )
    assert rows == expected, (seed, w, m, delayed)
    wrong = set(e) - delayed if w == "clash" else delayed
    first = min(delayed, default=64)
    assert c["qualified"] == len(valid)
    assert c["error"] == c["a_hurt"] == len(wrong)
    assert c["b_hurt"] == len(wrong) * (w == "clash") and c["b_late"] == c["split"] == 0
    assert c["qualified_error"] == len(wrong & valid)
    assert c["first_error"] == (first in wrong)
    assert c["before_first_error"] == len({i for i in wrong if i < first})
    assert c["after_first_error"] == len({i for i in wrong if i > first})
    assert c["tail_error"] == len({i for i in wrong if i >= 48})
    for offset, prefix in ((0, ""), (48, "tail_")):
        n, nl, nd = (
            64 - offset,
            len([i for i in l if i >= offset]),
            len([i for i in delayed if i >= offset]),
        )
        assert c[prefix + "a"] == 10 * n - 2 * nl * (w != "long") + nd * (
            -1 if w == "clash" else 1
        )
        assert c[prefix + "b"] == 8 * n - 2 * nl * (w != "long") - 2 * nd * (
            w == "clash"
        )
    assert c["a_late"] == len(delayed) * (w != "clash")
    assert c["wait"] == len(e) * 4 + len(l) * 2 * (w == "long") - len(delayed) * (
        4 if w == "clash" else 2
    )
    assert c["drain"] == c["a"] and c["b_elapsed"] == c["b"] - 4 * 64
