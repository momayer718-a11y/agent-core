"""Symbolic forward reachability. Never consult forecasts to prune a job."""
from collections import Counter
from functools import cache
from check_many import index, optimum
from check_two import records, track


def feasible(paths, blind, budget):
    """Explore prefixes by length. Each index set describes old views still live.

    Seen[0] encodes past empty-hand views. Seen[i+1] remembers prior pickups in
    blind lane i by the other lanes then off-bay. Any non-bay address ceases
    to be live at the next move of its lane. No need to track sighted pickups:
    equality would imply traversal of the same unordered pair of stable views.
    """
    n = len(paths)
    goal = tuple(len(path)-1 for path in paths)
    active = tuple(i for i in range(n) if blind >> i & 1)
    clear = [sum(1 << x for x in range(1 << n) if x & (1 << i)) for i in range(n)]
    front = {((0,)*n, (1,)+(0,)*n)}
    states = 0
    for _ in range(sum(goal)+1):
        states += len(front)
        if states > budget:
            raise RuntimeError("reachability budget")
        following = set()
        for pos, seen in front:
            if pos == goal:
                return True, states
            off = sum(1 << i for i in range(n) if paths[i][pos[i]] is not None)
            for i in range(n):
                if pos[i] == goal[i]:
                    continue
                remainder = off & ~(1 << i)
                next_mask = remainder | ((1 << i) if paths[i][pos[i]+1] is not None else 0)
                live = [s & ~clear[i] for s in seen]
                if live[0] & (1 << next_mask):
                    continue
                live[0] |= 1 << next_mask
                if i in active:
                    if live[i+1] & (1 << remainder):
                        continue
                    live[i+1] |= 1 << remainder
                following.add((pos[:i] + (pos[i]+1,) + pos[i+1:], tuple(live)))
        front = following
        if not front:
            return False, states
    raise AssertionError("unreachable")


def actual_views(paths, mask, word, execute):
    # Model each bin by its original item. Use a separate target permutation.
    inventory = {(i, c): (i, c) for i, path in enumerate(paths) for c in path if c is not None}
    cells = set(inventory) | {(i, None) for i in range(len(paths))}
    target = {}
    for i, path in enumerate(paths):
        for value in path:
            if value is None:
                continue
            g, j = value
            if j:
                to = (g, j-1)
            elif g == "exit":
                to = None
            else:
                to = max(c for c in path if c is not None and c[0] == g)
            target[i, to] = i, value
    plan = {}
    pos = [0]*len(paths)

    def observe(hand, empty):
        return hand, frozenset((i, c) for i, c in empty
                              if i != hand or not mask & (1 << i))

    def operation(key, act):
        if key in plan:
            return [plan[key][0], len(plan)]
        plan[key] = len(plan), act

    holes = {(i, None) for i in range(len(paths))}
    for i in map(int, word):
        dest = i, paths[i][pos[i]]
        pos[i] += 1
        src = i, paths[i][pos[i]]
        clash = operation(observe(None, holes), src)
        if clash:
            return clash
        holes.add(src)
        clash = operation(observe(i, holes), dest)
        if clash:
            return clash
        holes.remove(dest)
    assert all(tick == len(path)-1 for tick, path in zip(pos, paths))
    clash = operation(observe(None, holes), None)
    if clash or not execute:
        return clash
    hand = lane = None
    for step in range(2*len(word)+1):
        tick, cell = plan[observe(lane, cells-set(inventory))]
        assert tick == step
        if cell is None:
            assert hand is None and inventory == target and step == 2*len(word)
        elif hand is None:
            lane = cell[0]
            hand = inventory.pop(cell)
        else:
            assert lane == cell[0] and cell not in inventory
            inventory[cell] = hand
            hand = lane = None


def audit_grip():
    expected = {(g, p, mask) for s, g, p in index() if s != "stress"
                for mask in range(1 << len(g))}
    original = {(tuple(map(tuple, r["job"])), r["p"]): (r["word"], not r["repeat"])
                for r in records("many.jsonl") if r["series"] != "stress"}
    counters = {n: Counter() for n in range(2, 5)}
    budget, half_budget = 20_000_000, 1_800_000
    extra = 0

    @cache
    def distinct(paths):
        nonlocal extra
        loss, states = optimum(paths, 3_000_000-extra)
        extra += states
        return 1 + sum(len(path)-1 for path in paths) - loss

    for r in records("grip.jsonl"):
        job, p, mask = tuple(map(tuple, r["job"])), r["p"], r["mask"]
        expected.remove((job, p, mask))
        n = len(job)
        paths = tuple(tuple(track(g, p if i == n-1 else 0)) for i, g in enumerate(job))
        old, valid = original[job, p]
        room = [distinct(paths[:i]+paths[i+1:]) for i in range(n)]
        guess = valid and all(len(paths[i])-1 <= room[i] for i in range(n) if mask >> i & 1)
        assert room == r["room"] and guess == r["fits"]
        assert actual_views(paths, mask, old, False) == r["clash"]
        ok, states = feasible(paths, mask, budget)
        budget -= states
        assert ok == (r["word"] is not None), r
        if ok:
            assert actual_views(paths, mask, r["word"], True) is None
            half_budget -= 2*len(r["word"])
        if not mask:
            assert valid == ok == (r["clash"] is None)
        c = counters[n]
        c.update(n=1, original=int(valid), direct=int(r["clash"] is None),
                 fp=int(guess and not ok), fn=int(ok and not guess), accepted=int(ok),
                 states=states, generated=r["states"], steps=2*len(r["word"] or ""))
    assert not expected and half_budget >= 0
    assert sum(c["generated"] for c in counters.values()) <= 20_000_000
    for n, c in counters.items():
        print("grip", n, dict(c))
    print("grip independent states", 20_000_000-budget, "projection audit", extra)
    distinct.cache_clear()


if __name__ == "__main__":
    assert __debug__
    audit_grip()
