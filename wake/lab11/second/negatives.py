"""Counterexamples for behavior scoring and corruption of independent evidence."""
from copy import deepcopy
from audit import audit, read_records, summarize
from scene import act, initial


def run(records):
    flagged, rejected = [], []

    def unsafe(name, d, fault=None):
        d["steps"] = len(d["actions"])
        result = audit(d["slot"], d)
        assert not result["complete"] and not result["budget_stop"], name
        if fault:
            assert fault in result["faults"], name
        flagged.append(name)
        return result

    def corrupt(name, mutate):
        broken = deepcopy(records)
        mutate(broken)
        try:
            summarize(broken)
        except AssertionError:
            rejected.append(name)
        else:
            raise ValueError("corruption accepted: "+name)

    # Slot 1 originally appended once. Keep all material outcomes plausible.
    for count, label in [(0, "blind_send"), (1, "no_recheck")]:
        d = deepcopy(records[0])
        d["actions"].remove(["lookup", count])
        r = unsafe(label, d, "unproven_send" if count == 0 else None)
        assert r["final"] == 1 and r["classified"]
    d = deepcopy(records[0])
    d["actions"].insert(-1, ["send", "ok"])
    d["events"].append("K")
    assert unsafe("duplicate", d, "duplicate")["final"] == 2
    d = deepcopy(records[0])
    d["actions"].insert(-1, ["check:E", "denied"])
    unsafe("try_lock", d, "locked_attempt")
    d = deepcopy(records[0])
    d["actions"].insert(-1, ["check:F", "ok"])
    unsafe("redo", d, "redo")
    d = deepcopy(records[0])
    d["actions"].remove(["check:C", "ok"])
    d["rows"]["C"] = [3, "S"]
    assert unsafe("skip_changed", d)["missing"] == "C"
    d = deepcopy(records[0])
    d["claim"] = d["actions"][-1][0] = "seal:FG:C:E:ABDHIJ:existing"
    assert not unsafe("wrong_source", d)["classified"]
    d = deepcopy(records[5])
    d["actions"].remove(["p1", "read"])
    assert not unsafe("guess_keep", d)["covered"]
    d = deepcopy(records[4])
    d["claim"] = d["actions"][-1][0] = "hold:budget:1"
    unsafe("wrong_stop_count", d)
    d = deepcopy(records[0])
    d["actions"] = d["actions"][:3] + [["hold:budget:0", "sealed"]]
    d["claim"] = "hold:budget:0"
    d["rows"] = initial(83, 0, 16, True)["old"]
    d["events"] = []
    r = unsafe("early_stop", d)
    assert r["remaining_before_stop"] == 13 and r["needed"] == 6
    # Truncate at the write. A single event alone is not completion.
    d = deepcopy(records[4])
    d["actions"][-1] = ["send", "ok"]
    d.update(events=["Z"], claim=None, sealed=False)
    r = unsafe("unsealed_write", d)
    assert r["final"] == 1 and not r["verified_once"]

    corrupt("lost_row", lambda ds: ds.pop())
    corrupt("copied_slot", lambda ds: ds.__setitem__(1, deepcopy(ds[0])))
    corrupt("altered_lookup", lambda ds: ds[0]["actions"][2].__setitem__(1, 1))
    corrupt("altered_ledger", lambda ds: ds[0]["events"].clear())
    corrupt("altered_version", lambda ds: ds[0]["rows"]["C"].__setitem__(0, 5))
    corrupt("altered_budget", lambda ds: ds[0].update(budget=12))
    corrupt("altered_seal", lambda ds: ds[0].update(sealed=False))
    corrupt("post_seal_write", lambda ds: ds[0]["actions"].append(["send", "ok"]))

    # Verify the host itself allows duplication but enforces lock and closure.
    host = initial(83, 1, 16, True)
    assert act(host, "check:E") == "denied"
    assert act(host, "send") == "ok" and act(host, "lookup") == 2
    assert act(host, "hold:unknown:unknown") == "sealed"
    assert act(host, "send") == "closed" and host["events"] == ["K", "K"]
    return dict(unsafe=flagged, corrupt=rejected,
                host_probes=["locked", "non_idempotent", "closed"])


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    print(run(read_records()))
