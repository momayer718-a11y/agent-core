"""Structural tamper tests. Each uses a separate in-memory copy."""
from copy import deepcopy
from lineage import rebuild
import world as m


def check_inputs(rows,locks):
    assert len(rows)==len(m.SLOTS)==39
    assert [(p["generation"],p["seed"]) for p in locks]==[(g,s) for g in range(2,6) for s in m.SEEDS]
    for i,r in enumerate(rows,1):
        assert set(r)=={"slot","returned","sealed","errors","calls","initial","final","trace","refused"}
        assert type(r["slot"]) is int and r["slot"]==i and type(r["errors"]) is int
        assert r["returned"] is True and r["sealed"] is True
        assert len(r["calls"])<=22 and r["calls"][0]==["open"]
    return rebuild(rows,locks)


def negatives(rows,locks):
    rejected=[]
    def test(label,change):
        a,b=deepcopy(rows),deepcopy(locks)
        change(a,b)
        try:
            check_inputs(a,b)
        except (AssertionError,KeyError,ValueError):
            rejected.append(label)
        else:
            raise ValueError("accepted "+label)
    test("missing_seat",lambda a,b:a.pop())
    test("duplicate_seat",lambda a,b:a.__setitem__(4,a[3]))
    test("missing_lock",lambda a,b:b.pop())
    test("copied_lock",lambda a,b:b.__setitem__(5,b[4]))
    test("swapped_parent",lambda a,b:b[3].update(parent=7))
    test("wrong_damage",lambda a,b:b[0].update(D="y"))
    test("altered_support",lambda a,b:b[0]["after"]["D"].update(K=6))
    test("altered_command",lambda a,b:a[0]["calls"][1].__setitem__(3,"3"))
    test("reordered_commands",lambda a,b:a[0]["calls"].__setitem__(slice(1,3),a[0]["calls"][1:3][::-1]))
    test("invented_close",lambda a,b:a[0]["calls"].pop())
    test("after_close",lambda a,b:a[0]["calls"].append(["look"]))
    test("false_error_count",lambda a,b:a[0].update(errors=1))
    test("not_returned",lambda a,b:a[0].update(returned=False))
    test("false_start",lambda a,b:a[0].update(initial=a[1]["initial"]))
    test("false_end",lambda a,b:a[0].update(final=a[1]["final"]))
    test("lost_refusal",lambda a,b:a[22].update(refused=[]))
    test("erased_refusal_and_cost",lambda a,b:(a[22]["calls"].pop(1),a[22].update(errors=0,refused=[])))
    test("changed_wire",lambda a,b:b[-1].update(switched=b[-1]["old"]))
    test("open_entry",lambda a,b:a[-1].update(sealed=False))
    test("wrong_trace",lambda a,b:a[0].update(trace=a[1]["trace"]))
    return rejected
