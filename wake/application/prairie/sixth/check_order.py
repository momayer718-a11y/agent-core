"""Reverse interval audit plus physical replay of all recorded witnesses."""
from itertools import product
from check_grip import actual_views, records, track


def reverse_optimal(g, limit):
    # A valid alternating segment remains valid in reverse. Reversing a move
    # preserves the other lane's view. Only a repeat of a bay can collide.
    path = track(g)
    n = len(path)-1
    cost = {(n, n): 0}
    work = 0
    for x in range(n, -1, -1):
        for y in range(n, -1, -1):
            work += 1
            for first in (0, 1):
                hand_bays = [False, False]
                joint_bay = path[x] is path[y] is None
                i, j, lane = x, y, first
                while (i, j)[lane] > 0:
                    work += 1
                    if work > limit:
                        raise RuntimeError("interval budget")
                    # Read only a bay predicate. Non-bay slots do not recur.
                    if path[(j, i)[lane]] is None:
                        if hand_bays[lane]:
                            break
                        hand_bays[lane] = True
                    if lane == 0:
                        i -= 1
                    else:
                        j -= 1
                    if path[i] is path[j] is None:
                        if joint_bay:
                            break
                        joint_bay = True
                    cost[i, j] = min(cost.get((i, j), 2*n+1), cost[x, y]+1)
                    lane ^= 1
    return cost[0, 0]-1, work


def audit_order():
    wanted = {(s,)*k for s in range(2, 6) for k in range(1, 9)}
    mixed = {t for k in range(2, 8) for t in product((2, 3), repeat=k) if 2 in t and 3 in t}
    wanted |= mixed
    extra = {tuple(r["g"]): r for r in records("paired.jsonl")}
    assert set(extra) == mixed and len(records("paired.jsonl")) == 240
    budget, steps, forward = 3_000_000, 0, 0
    for r in records("order.jsonl"):
        g = tuple(r["g"])
        wanted.remove(g)
        p, work = reverse_optimal(g, budget)
        budget -= work
        forward += r["work"]
        assert p == r["p"] == r["expected"] == (2*len(g)+2)//3
        paths = [track(g), track(g), track([], p)]
        if g in mixed:
            assert r["blindT"] is None and extra[g]["p"] == p
            word = extra[g]["word"]
        else:
            word = r["blindT"]
        for mask, s in [(3, r["word"]), (7, word)]:
            assert actual_views(paths, mask, s, True) is None
            steps += 2*len(s)
    assert not wanted and forward <= 3_000_000
    ref = {(tuple(map(tuple, r["job"])), r["p"], r["mask"]): r["word"] is not None
           for r in records("grip.jsonl") if len(r["job"]) == 2 and r["mask"] in (1, 2)}
    assert len(ref) == 774
    count = 0
    for r in records("single.jsonl"):
        g, p, m = tuple(map(tuple, r["job"])), r["p"], r["mask"]
        assert ref.pop((g, p, m)) == (r["word"] is not None)
        if r["word"] is not None:
            assert actual_views([track(g[0]), track(g[1], p)], m, r["word"], True) is None
            steps += 2*len(r["word"])
            count += 1
    assert not ref and steps <= 500_000
    print("order", forward, "forward", 3_000_000-budget, "backward", steps, "half steps",
          count, "single feasible", "272 paired")


if __name__ == "__main__":
    assert __debug__
    audit_order()
