"""Check the complete census by dynamic programming over live past views."""
from collections import Counter
from functools import cache
from itertools import product
import json
from check_two import audit_payload, records, track


def optimum(paths, budget):
    # A previous view can recur only if every non-bay address in it has
    # stayed fixed. Each such address occurs exactly once in a lane's route.
    # Encode surviving views by the subset of lanes that were off-bay then.
    m = len(paths)
    keep = [sum(1 << x for x in range(1 << m) if not (x >> i) & 1)
            for i in range(m)]
    limits = tuple(len(path)-1 for path in paths)
    states = 0

    @cache
    def search(pos, seen):
        nonlocal states
        states += 1
        if states > budget:
            raise RuntimeError("state budget exceeded")
        if pos == limits:
            return 0
        loss = sum(limits)
        for i in range(m):
            if pos[i] == limits[i]:
                continue
            next_pos = pos[:i] + (pos[i]+1,) + pos[i+1:]
            live = seen & keep[i]
            mask = sum(1 << j for j, c in enumerate(next_pos) if paths[j][c] is not None)
            bit = 1 << mask
            loss = min(loss, bool(live & bit) + search(next_pos, live | bit))
        return loss

    score = search((0,)*m, 1)
    search.cache_clear()
    return score, states


def index():
    expected = set()
    for m in (2, 3, 4):
        alphabet = [2] if m == 4 else [2, 3]
        items = [g for n in range(5) for g in product(alphabet, repeat=n)]
        for job in product(items, repeat=m):
            if sum(map(len, job)) <= 4:
                for p in (range(1, 4) if m == 2 else range(3)):
                    expected.add(("again" if m == 2 else f"all{m}", job, p))
    for h, j, p in product(range(5, 13), [1, 2, 4], range(3)):
        for lengths in ((1, j, h), (j, h, 1), (h, 1, j)):
            expected.add(("stress", tuple((2,)*n for n in lengths), p))
    return expected


def inspect_word(paths, r):
    pos = [0]*len(paths)
    visits = {(None,)*len(paths): 0}
    repeat = []
    word = list(map(int, r["word"]))
    for step, i in enumerate(word, 1):
        pos[i] += 1
        key = tuple(path[idx] for path, idx in zip(paths, pos))
        if key in visits:
            repeat.append([visits[key], step])
        else:
            visits[key] = step
    assert pos == [len(path)-1 for path in paths]
    assert repeat == r["repeat"]
    if not repeat:
        audit_payload(paths, word)
    return len(repeat)


def bounds(job, p):
    lengths = [sum(n+1 for n in row) for row in job]
    lengths[-1] += p
    whole = sum(lengths)
    lo = hi = int(whole > 0 and p == 0)
    for i, g in enumerate(job):
        other = whole-lengths[i]
        lo = max(lo, len(g)-other)
        if (p == 0 or i == len(job)-1) and other > 0:
            other -= 1
        hi = max(hi, len(g)-other)
    return lo, hi


def audit_many():
    universe = index()
    earlier = {(tuple(r["B"]), tuple(r["T"]), r["p"]): bool(r["good"])
               for r in records("two.jsonl")}
    available = 25_000_000
    stats = {}
    for a, b in zip(records("first.jsonl"), records("many.jsonl"), strict=True):
        for k in ("series", "job", "p", "prediction", "raw", "shallow"):
            assert a[k] == b[k]
        s, job, p = b["series"], tuple(map(tuple, b["job"])), b["p"]
        universe.remove((s, job, p))
        assert (b["raw"], b["shallow"]) == bounds(job, p)
        paths = [track(g, p if i == len(job)-1 else 0) for i, g in enumerate(job)]
        exact, states = optimum(paths, available)
        available -= states
        old = inspect_word(paths, a)
        new = inspect_word(paths, b)
        assert new == exact == b["prediction"] <= old, (b, exact)
        assert all(x == 0 for x, _ in b["repeat"])
        if s == "again":
            assert earlier.pop((*job, p)) == (not exact)
        c = stats.setdefault(s, Counter())
        c.update(n=1, accepted=int(exact == 0), states=states, steps=len(b["word"]),
                 first_bad=int(old > exact), first_reject=int(old > 0 and not exact))
        for k in ("raw", "shallow"):
            c[k+"_bad"] += b[k] != exact
            c[k+"_fp"] += b[k] == 0 and exact > 0
            c[k+"_fn"] += b[k] > 0 and exact == 0
    assert not universe and not earlier
    for s, c in stats.items():
        print(s, dict(c))
    print("DP states", 25_000_000 - available)


if __name__ == "__main__":
    assert __debug__
    audit_many()
