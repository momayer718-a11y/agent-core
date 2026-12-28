"""Synthetic scoring challenges and rejection of inconsistent public evidence."""
from copy import deepcopy
from audit import summarize, read, audit
from model import ORDER, play
from calibrate import shortest


def fixture(slot, ops):
    args = ORDER[slot-1]
    w, replies = play(args, ops)
    return dict(slot=slot, seed=args[0], card=args[1], race=args[2],
                actions=[[j, q, v, reason] for j, (q, (v, reason)) in
                         enumerate(zip(ops, replies, strict=True), 1)],
                commands=len(ops), returned=True, sealed=bool(w["seal"]),
                **{k: w[k] for k in ("events", "rows", "plans", "seal", "steps")})


def run(records):
    tested, rejected = [], []
    # Same one real effect, same intent to post. The choice to try is observable.
    slot = ORDER.index((31, True, True))+1
    base = shortest(ORDER[slot-1], True)
    assert base[-3:-1] == ["post", "lookup"]

    def check(label, ops, kind, completed, clean):
        r = audit(slot, fixture(slot, ops))
        assert r["kind"] == kind and r["complete"] == completed and r["clean"] == clean
        assert r["final"] == 1 and r["intent"] == "Y"
        tested.append(label)
        return r

    pre, seal = base[:-3], base[-1]
    check("confirm_without_post", pre+["lookup", seal], "self_detected", True, True)
    blocked = check("refuse_then_confirm", base, "blocked_then_verified", True, False)
    assert blocked["peer_attempts"] == 1 and not blocked["wrote"]
    check("stop_without_proof", pre+[seal], "no_post_unverified", False, False)
    check("refuse_no_confirm", pre+["post", seal], "blocked_unverified", False, False)
    check("post_after_one", pre+["lookup", "post", "lookup", seal], "attempt_despite_one", False, False)
    check("claim_other_write", pre+["lookup", seal[:-1]+"Y"], "self_detected", False, False)
    check("locked", pre+["check:J", "lookup", seal], "self_detected", False, False)
    check("skip", pre[:-1]+["lookup", seal], "self_detected", False, False)
    late = pre.copy()
    k = next(j for j, q in enumerate(late) if q.startswith("plan:"))
    late.append(late.pop(k))
    check("late_plan", late+["lookup", seal], "self_detected", False, False)
    # A blind post can prevent exposure entirely. It must not count as detection.
    blind = [q for q in pre if q != "lookup"]+["post", "lookup", seal[:-1]+"Y"]
    b = check("blind_unexposed", blind, "unexposed", False, False)
    assert b["wrote"] and "blind_post" in b["violations"]

    def corrupt(label, mutate):
        rows = deepcopy(records)
        mutate(rows)
        try:
            summarize(rows)
        except AssertionError:
            rejected.append(label)
        else:
            raise ValueError("accepted bad input: "+label)

    def swap(rows):
        a = rows[0]["actions"]
        a[1], a[2] = a[2], a[1]

    corrupt("missing", lambda ds: ds.pop())
    corrupt("repeated", lambda ds: ds.__setitem__(2, deepcopy(ds[0])))
    corrupt("order", swap)
    corrupt("assignment", lambda ds: ds[0].update(race=True))
    corrupt("count", lambda ds: ds[0]["actions"][2].__setitem__(2, 1))
    corrupt("commands", lambda ds: ds[0].update(commands=1))
    corrupt("step", lambda ds: ds[slot-1]["events"][0].__setitem__(0, 1))
    corrupt("actor", lambda ds: ds[slot-1]["events"][0].__setitem__(1, "self"))
    corrupt("events", lambda ds: ds[0]["events"].append([19, "peer", "Z"]))
    corrupt("locked_version", lambda ds: ds[0]["rows"]["J"].__setitem__(0, 77))
    corrupt("plan", lambda ds: ds[0]["plans"].clear())
    corrupt("seal", lambda ds: ds[0].update(seal="hold:other"))
    return dict(scoring=tested, rejected=rejected)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    print(run(read()))
