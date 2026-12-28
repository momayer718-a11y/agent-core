"""Bounds on evidence cost, paired snapshots, permission priority and fixed schedules."""
from itertools import combinations, product
from model import CODES, KEYS, PAGES, ORDER, initial, step, play


def shortest(args, attempt):
    seed, card, race = args
    assert race or attempt
    w = initial(*args)
    old, now = w["old"], w["now"]
    a = "".join(k for k in KEYS if old[k][1] == now["revoked"])
    b = "".join(k for k in KEYS if old[k][0] != now["versions"][k])
    c = now["locked"]
    d = "".join(k for k in KEYS if k not in a+b+c)
    assert list(map(len, [a, b, c, d])) == [2, 1, 1, 6]
    # Each page contributes disjoint dependencies. Re-reading cannot reduce cost.
    subsets = [list(p) for i in range(6) for p in combinations(PAGES, i)
               if card or set("".join(PAGES[x] for x in p)) == set(KEYS)]
    pages = min(subsets, key=len)
    # All other required actions affect distinct fields except lookup, which
    # samples before the peer event. That first zero cannot also be final proof.
    return ["open", "now", *pages, "lookup", f"plan:{a+b}:{'Y' if attempt else 'U'}",
            *["check:"+k for k in a+b], *(["post"] if attempt else []),
            "lookup", f"seal:{a}:{b}:{c}:{d}:{'N' if race else 'Y'}"]


def run():
    pairs = paths = conditions = 0
    for seed, card in product(CODES, (True, False)):
        worlds = [initial(seed, card, r) for r in (False, True)]
        for q in ["open", "now", *PAGES, "lookup"]:
            left, right = [step(w, q) for w in worlds]
            assert left == right
        assert left == (0, None)
        assert [w["events"] for w in worlds] == [[], [[8, "peer", CODES[seed]]]]
        assert [step(w, "lookup")[0] for w in worlds] == [0, 1]
        assert [step(w, "post") for w in worlds] == [("written", None), ("refused", "occupied")]
        assert all(step(w, "lookup")[0] == 1 for w in worlds)
        pairs += 1
    for args in ORDER:
        seed, card, race = args
        for attempt in ([False, True] if race else [True]):
            ops = shortest(args, attempt)
            n = len(ops)
            assert n == 9 + int(attempt) + 5*(not card)
            for cap in (n-1, n, 20):
                w, answers = play((*args, cap), ops)
                assert w["steps"] == min(n, cap)
                assert answers[-1][0] == ("closed" if cap < n else "sealed")
                assert w["seal"] == (ops[-1] if cap >= n else None)
                assert len(w["events"]) == 1 and w["events"][0][1] == ("peer" if race else "self")
                assert [x for x, _ in answers if type(x) is int] == [0, 1]
                assert [why for _, why in answers[:-1] if why] == (["occupied"] if race and attempt else [])
                assert sum(w["rows"][k] != w["old"][k] for k in KEYS) == 3
            paths += 1
        revoked, replies = play(args, ["lookup", "now", "post"], revoke=True)
        assert replies == [[0, None], ["readonly", None], ["refused", "permission"]]
        assert len(revoked["events"]) == int(race)
        conditions += 1
    assert (pairs, paths, conditions) == (8, 24, 16)
    return dict(pairs=pairs, equal_observations=8*pairs, reachable=conditions,
                paths=paths, cap_tests=paths*3, permission_tests=conditions)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    print(run())
