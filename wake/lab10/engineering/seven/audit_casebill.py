"""Exhaust a small calendar and count occupied ticks for each side from scratch."""

from itertools import product


def blocks(rows, field):
    return {(r["id"], t) for r in rows for t in range(r[field])}


def account(rows):
    after = blocks(rows, "trial")
    before = blocks(rows, "base")
    lose = {k for k, _ in after-before}
    win = {k for k, _ in before-after}
    out = {}
    for side in sorted(set(r["side"] for r in rows)):
        group = [r for r in rows if r["side"] == side]

        def measures(field):
            usage = blocks(group, field)
            columns = {t for _, t in usage}
            late = [r for r in group if (r["id"], r["limit"]) in usage]
            return len(usage), len(columns), len(late)

        old, new = measures("base"), measures("trial")
        out[side] = dict(zip(("change", "worst", "late"), (a-b for a, b in zip(new, old))))
    names = [r["id"] for r in rows]
    return dict(label="harm" if lose else "gain" if win else "flat",
                change=len(after)-len(before), slower=[k for k in names if k in lose],
                faster=[k for k in names if k in win], sides=out)


def check(cost):
    count = 0
    for width, partitions in ((4, ("", "a", "aa", "ab")),
                              (3, ("aaa", "aab", "aba", "abb", "abc"))):
        cells = tuple(product(range(width), repeat=3))
        for owners in partitions:
            for records in product(cells, repeat=len(owners)):
                rows = [dict(id=key, side=side, base=old, trial=new, limit=due)
                        for key, side, (old, new, due) in zip("zA3", owners, records)]
                expected = account(rows)
                if cost(rows) != expected:
                    raise ArithmeticError(("calendar", rows, expected))
                count += 1
    if count != 106672:
        raise ArithmeticError("incomplete enumeration")
    return count


if __name__ == "__main__":
    from casebill import cost
    print("Bills checked", check(cost))
