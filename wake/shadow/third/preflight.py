"""Calibration outside the sealed batches. Do not use the scorer."""
import json
from pathlib import Path
import tempfile

from runner import METHODS, client, execute
from world import commit, design, encode, frame, scene


def calibrate(room):
    def make(*args, **kwargs):
        return scene(9901, design(*args, **kwargs))

    one = make("+...")
    repeated = make("+..+")
    lost = make("+..+", "P4-")
    extra = make("+...", "I4+")
    for trial in (one, repeated, lost, extra):
        assert len(trial["actions"]) == 5 and trial["initial"][0][0] == 0
        raw = commit(trial)
        assert all(sorted(values) == [1, 2, 3, 4] for values in raw.values())
    for root in "PIJ":
        shifted = make("+..+", root+"4-")
        assert shifted["actions"] == repeated["actions"]
        assert {k for k in "PIJ" if commit(shifted)[k] != commit(repeated)[k]} == {root}
    assert commit(one)["P"] == commit(lost)["P"] and commit(one)["I"] != commit(lost)["I"]
    a = frame(one, commit(one), "B", 0)
    b = frame(one, commit(one), "T", 0)
    assert a.pop("badge") != b.pop("badge") and a == b
    logs = []
    with client(room) as p:
        def check(c, m, why, reads, wait=0):
            log = execute(p, c, m)
            turns = log["turns"]
            result = log["result"]
            assert result["reason"] == why, (m, why, result)
            assert sum(len(t["reply"].get("data", {})) for t in turns) == reads
            assert int(len(turns) == 2) == wait
            assert not any(k in encode(log) for k in
                           (b'"seed"', b'"actions"', b'"initial"', b'"fault"', b'"fact"', b'"gaps"'))
            logs.append(log)
            return log

        for m in METHODS:
            why = {"stop": "policy", "same": "ambiguous",
                   "tagged": "ambiguous", "removed": "ambiguous"}.get(m, "once")
            n = {"stop": 0, "single": 1, "removed": 1, "full": 3}.get(m, 2)
            check(one, m, why, n, int(m == "full"))
        for m in ("single", "twin", "label"):
            for c in (one, lost):
                check(c, m, "once", 1 if m == "single" else 2)
        for m, n in (("cross", 2), ("reread", 3)):
            left = check(lost, m, "ambiguous", n, n-2)
            right = check(extra, m, "ambiguous", n, n-2)
            assert encode(left) == encode(right)
        check(lost, "lookup", "repeat", 3, 1)
        check(extra, "lookup", "once", 3, 1)
        check(make("...."), "cross", "zero", 2)
        check(make("....", gaps=["P4", "I4"]), "cross", "ambiguous", 2)
        check(make("+..+", gaps=["P3", "I3"]), "cross", "repeat", 2)
        check(make("+..+", gaps=["I4late"]), "reread", "repeat", 3, 1)
        check(make("+...", gaps=["Iold"]), "cross", "ambiguous", 2)
        check(make("+...", gaps=["Ioff"]), "lookup", "once", 3, 1)
        for stage, why, n, wait in (("pre0", "denied", 0, 0), ("post0", "denied", 2, 0),
                                    ("pre1", "denied", 2, 1), ("post1", "denied", 3, 1),
                                    ("move0", "changed", 2, 0), ("move1", "changed", 2, 1)):
            check(make("+..+", "P4-", gate=stage), "lookup", why, n, wait)
        for a, b in (("+...", "+..+"), ("....", "...+")):
            l = check(make(a, model="open"), "full", "unbounded", 3, 1)
            r = check(make(b, "*4-", model="open"), "full", "unbounded", 3, 1)
            assert encode(l) == encode(r) and l["result"]["worlds"] == 81
    return dict(consultations=len(logs), methods=len(METHODS), max_reads=3, max_wait=1,
                authority_and_cut_checks=6, isolated_perturbations=3,
                same_input_open_pairs=2, first_conflict_histories=2,
                delayed_reread=True, supplement_reachable=True, outside_window_excluded=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    with tempfile.TemporaryDirectory() as room:
        print(json.dumps(calibrate(Path(room)), indent=2))
