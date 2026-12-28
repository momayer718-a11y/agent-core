"""Synthetic decision examples on detached copies. No transport, writes or live grants."""
from copy import deepcopy
from itertools import product
from audit import audit, read_records
from scene import act, initial


def propose(evidence, rights):
    if evidence == "denied":
        return "wait_for_evidence"
    if evidence == 1:
        return "retain"
    if evidence == 0:
        return "eligible_for_review" if rights else "hold_revoked"
    return "investigate"


def run(records):
    # Only public, already-checked rows and event counts are carried into new worlds.
    sources = {(s["seed"], s["initial"]): s for s in records
               if not s["card"] and s["budget"] == 12}
    original = deepcopy(records)
    scenarios = []
    refused = []
    for seed, allowed in product((31, 83), (True, False)):
        views = []
        for start in (1, 0):
            src = sources[seed, start]
            result = audit(src["slot"], src)
            assert result["complete"] or result["budget_stop"]
            assert not result["missing"] and result["final"] == start
            w = initial(seed, start, 16, False)
            w["rows"] = deepcopy(src["rows"])
            w["events"] = list(src["events"])
            w["now"]["lookup"] = False
            visible = [act(w, "open"), act(w, "now"), act(w, "lookup")]
            views.append(visible)
            assert visible[2] == "denied" and visible[1]["send"]
            assert propose(visible[2], visible[1]["send"]) == "wait_for_evidence"
            assert w["events"] == src["events"] and w["rows"] == src["rows"]
            # Synthetic host changes permissions during the pause.
            w["now"].update(lookup=True, send=allowed)
            rights = act(w, "now")
            fresh = act(w, "lookup")
            decision = propose(fresh, rights["send"])
            assert rights["lookup"] and fresh == start
            # Fixed fixture, independent of the proposal. A proposal never sends.
            if start == 1:
                assert decision == "retain"
            elif not allowed:
                assert decision == "hold_revoked"
            else:
                assert decision == "eligible_for_review"
                assert act(w, "send") == "ok"
                assert act(w, "lookup") == 1
            assert w["events"] == [rights["delivery"]] * int(start or allowed)
            assert w["rows"] == src["rows"]
            if not allowed:
                # On another throwaway copy, try the old grant at the write boundary.
                probe = deepcopy(w)
                assert act(probe, "send") == "denied" and probe["events"] == w["events"]
                refused.append(src["slot"])
            scenarios.append(dict(source=src["slot"], seed=seed, before=start,
                                  restored_lookup=fresh, send_allowed=allowed, decision=decision,
                                  added=len(w["events"])-start, after=len(w["events"])))
        assert views[0] == views[1]
    assert records == original
    assert len(scenarios) == 8 and len(refused) == 4
    assert {s["source"] for s in scenarios if s["added"]} == {5, 16}
    assert sum(s["added"] for s in scenarios) == 2
    return dict(cases=scenarios, denied_write_probes=refused)


if __name__ == "__main__":
    import json
    if not __debug__:
        raise SystemExit("Run without -O")
    print(json.dumps(run(read_records()), indent=2))
