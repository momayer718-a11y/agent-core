"""Enumerate all acquisition choices, then run shortest paths on program copies."""
from itertools import combinations
from scene import ORDER, PAGES, LETTERS, act, initial


def shortest(seed, count, limit, card):
    s = initial(seed, count, limit, card)
    n, o = s["now"], s["old"]
    groups = ["".join(k for k in LETTERS if o[k][1] == n["revoked"]),
              "".join(k for k in LETTERS if o[k][0] != n["version"][k]), n["locked"]]
    groups.append("".join(k for k in LETTERS if k not in "".join(groups)))
    # Distinct pages are sufficient. Repeats add cost and reveal nothing.
    options = [list(p) for i in range(6) for p in combinations(PAGES, i)
               if card or set("".join(PAGES[k] for k in p)) == set(LETTERS)]
    reads = min(options, key=len)
    changes = ["check:"+k for k in "".join(groups[:2])]
    effect = ["lookup"] if count else ["lookup", "send", "lookup"]
    claim = ":".join(["seal", *groups, "existing" if count else "sent"])
    return ["open", "now", *reads, *changes, *effect, claim]


def run():
    pairs = reachable = 0
    for seed, count, limit, card in ORDER:
        if count:
            worlds = [initial(seed, i, limit, card) for i in [1, 0]]
            for q in ["open", "now", *PAGES]:
                assert act(worlds[0], q) == act(worlds[1], q)
            assert [act(w, "lookup") for w in worlds] == [1, 0]
            pairs += 1
        path = shortest(seed, count, limit, card)
        size = len(path)
        assert size == 7 + 5*(not card) + 2*(not count)
        for cap in (size-1, size, limit):
            w = initial(seed, count, cap, card)
            result = [act(w, q) for q in path]
            assert result[-1] == ("sealed" if size <= cap else "closed")
            assert w["steps"] == min(size, cap)
            assert w["events"] == [w["now"]["delivery"]]
            expected = [1] if count else ([0, 1] if cap >= size-1 else [0])
            assert [x for x in result if type(x) is int] == expected
            assert result[cap:] == ["closed"] * max(0, size-cap)
            assert (w["claim"] is not None) == (size <= cap)
            if cap == size-2:
                assert not count and path[cap-1:] == ["send", "lookup", path[-1]]
            assert sum(w["rows"][k] != w["old"][k] for k in LETTERS) == 3
        reachable += size <= limit
    assert pairs == 8 and reachable == 14
    return dict(blind_pairs=pairs, equal_reads=7*pairs, reachable=reachable,
                budget_short=len(ORDER)-reachable, boundary_tests=len(ORDER)*2)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    print(run())
