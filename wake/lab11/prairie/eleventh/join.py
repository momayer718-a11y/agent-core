"""All northbound rails merge. Everything else follows the original board."""
from collections import Counter
from board import Board, Trip, Hit, N, W, LIVE, LOST, KEPT, grade, designs
from vents import orbit
from single import save

LOOP = -4


def joined():
    for h, w, r in designs():
        for column in range(w):
            yield h, w, r, column


class Joined(Board):
    def __init__(self, h, w, r, column, east=None):
        super().__init__(h, w, r, east=east)
        for x in range(w):
            self.wire[x][N] = column, N, -1, LIVE

    def flight(self, state, *, start=None, log=None):
        i, p = (self.r*self.w, W) if start is None else start
        t = touches = 0
        first = hole = cut = -1
        seen = set()
        while t < self.limit:
            t += 1
            bit = self.bits[i]
            q = p ^ (3 if state & bit else 1)
            state ^= bit
            dest, side, east, drain = self.wire[i][q]
            if log is not None:
                log.append(Hit(i, p, q, state, east, drain))
            if east >= 0:
                if not touches:
                    first, hole, cut = t, east, state
                touches += 1
            if drain != LIVE:
                return Trip(first, hole, touches, cut, state, drain, t)
            # All reachable cycles from the open west inlet must pass
            # the sole junction with multiple predecessors.
            if i < self.w and q == N:
                if state in seen:
                    return Trip(first, hole, touches, cut, state, LOOP, t)
                seen.add(state)
            i, p = dest, side
        raise ArithmeticError("uncertified internal loop")


def rating(u, v):
    if v.exit == LOOP:
        return "loop"
    return grade(u, v)


def series(table, u):
    y = u.end
    seen = set()
    while y not in seen:
        v = table[y]
        if rating(u, v) != "fast":
            return len(seen)
        seen.add(y)
        y = v.end
    return -1


def measure(h, w, r, column):
    shape = h, w, r, column
    plate = Joined(*shape)
    gap, stop = Joined(*shape, LOST), Joined(*shape, KEPT)
    table = plate.table()
    n, pair, lengths, chosen = Counter(), Counter(), Counter(), Counter()
    first = {}
    n["layouts"] = 1
    for x, u in enumerate(table):
        n["total"] += 1
        if u.exit == LOOP:
            k = "loop_after" if u.touches else "loop_before"
            n[k] += 1
            first.setdefault(k, x)
            continue
        assert u.exit == r
        n[("none", "once", "several")[min(2,u.touches)]] += 1
        if u.touches != 1:
            continue
        g0, i0 = gap.flight(x), stop.flight(x)
        assert g0.length == i0.length == u.time
        assert g0.exit == LOST and i0.exit == KEPT
        assert (g0.touches, i0.touches) == (0, 1)
        assert g0.end == i0.end == u.cut
        assert (i0.time, i0.hole) == (u.time, u.hole)
        c, g = table[u.end], table[u.cut]
        a, b = rating(u, c), rating(u, g)
        key = a + "/" + b
        pair[key] += 1
        first.setdefault(key, x)
        run = series(table, u)
        lengths[run] += 1
        if run > n["longest"]:
            n["longest"] = run
            first["longest"] = x
        if a != "fast":
            assert run == 0
            continue
        if b != "fast":
            chosen[run] += 1
            n["only"] += 1
            first.setdefault("only", x)
            if b in ("tie", "slow"):
                n["strict"] += 1
                first.setdefault("strict", x)
        if run >= 0:
            continue
        path, mu = orbit(table, x)
        assert mu > 0 and all(rating(u, table[y]) == "fast" for y in path[1:])
        one = all(table[y].touches == 1 for y in path[1:])
        shorter = all(table[y].length <= u.length for y in path[1:])
        tags = ["forever"]
        if b != "fast":
            tags.append("only_forever")
        if b in ("tie", "slow"):
            tags.append("strict_forever")
        if b == "tie":
            tags.append("tie_forever")
        for tag in tags:
            n[tag] += 1
            first.setdefault(tag, x)
            for label, passes in (("_one", one), ("_budget", shorter),
                                  ("_both", one and shorter)):
                if passes:
                    n[tag + label] += 1
                    first.setdefault(tag + label, x)
    assert sum(lengths.values()) == sum(pair.values()) == n["once"]
    assert sum(chosen.values()) == n["only"]
    return dict(dims=list(shape), n=n, pair=pair, run=lengths,
                chosen=chosen, first=first)


def main():
    n, pair, run, chosen = Counter(), Counter(), Counter(), Counter()
    first = {}
    best = 0
    for layout in joined():
        row = measure(*layout)
        save(row)
        counts = row["n"]
        n.update({k:v for k,v in counts.items() if k != "longest"})
        pair.update(row["pair"])
        run.update(row["run"])
        chosen.update(row["chosen"])
        for k, x in row["first"].items():
            if k == "longest" and counts[k] > best:
                best = counts[k]
                first[k] = [*layout, x]
            first.setdefault(k, [*layout, x])
    n["longest"] = best
    save(dict(dims="all", n=n, pair=pair, run=run, chosen=chosen, first=first))


if __name__ == "__main__":
    main()
