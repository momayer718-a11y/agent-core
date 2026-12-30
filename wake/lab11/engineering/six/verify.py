"""Reproduce the public evidence from a read-only directory, without network access."""

from copy import deepcopy
from io import StringIO
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))

import audit
import audit_core
import inherit
import press
import screen_test
import test_twoview
from twoview import render

ENTRY = """import runpy, sys
sys.path.insert(0, ".")
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def require(ok, reason):
    if not ok:
        raise AssertionError(reason)


def data(name):
    return (ROOT/name).read_bytes()


def replay(script, output=None, arg=None, journal=None):
    mode = ["-O"] if sys.flags.optimize else []
    cmd = [sys.executable, "-B", "-I", "-S", "-X", "utf8", *mode, "-c", ENTRY, script]
    run = subprocess.run(cmd+([arg] if arg else []), input=b"", cwd=ROOT,
                         capture_output=True, timeout=900)
    require(run.returncode == 0, (script, run.stderr[-1400:]))
    require(run.stderr == (data(journal) if journal else b""), (script, "journal"))
    if output:
        require(run.stdout == data(output), (script, "output"))
    return run.stdout


def module_tests():
    capture = StringIO()
    tests = unittest.defaultTestLoader.loadTestsFromModule(test_twoview)
    status = unittest.TextTestRunner(stream=capture).run(tests)
    require(status.wasSuccessful() and not status.skipped and status.testsRun == 12, capture.getvalue())
    rows = screen_test.read_screen(replay("example.py").decode("utf-8"))
    require([tuple(r[k] for k in ("id", "local", "action", "seen")) for r in rows] ==
            [("part.7", True, True, 0), ("part.2", None, False, None),
             ("other", False, None, 19), ("tail", True, False, 16)], "example")
    require(screen_test.run() == (8, 52488), "screen coverage")


def handoff_limits(separate):
    # Retrospective upper bound only, using the complete catalog of sites that
    # must keep waiting. Never used to set or change a recorded decision.
    long = (6, 0) if separate else (4, 2)
    start = press.old(True, *long)
    forbidden = [set(), set()]
    candidates = []
    for bits, flip, lag in press.calendars(4):
        for name in press.MODES:
            jobs = start+press.middle(bits, flip, lag, name, 2, *long)
            info = press.legacy(jobs, 416)
            packet = inherit.hand(info, separate=separate)
            if name == "move":
                candidates.append((info, packet))
            else:
                forbidden[0].add(info)
                forbidden[1].add(packet)
    usable = [sum(row[i] not in denied for row in candidates) for i, denied in enumerate(forbidden)]
    require(len(candidates) == 2048 and usable == [1872, 1856], "information ceiling")
    gaps = 0
    for info, packet in candidates:
        full = info not in forbidden[0]
        compressed = packet not in forbidden[1]
        peer = inherit.signals(packet, separate)[1]
        require(compressed == (peer is True) and (full or not compressed), "retained evidence")
        # Both preparations give the same send time. Test the signature
        # solely on these recorded tuples, without consulting the delay code.
        gap = (info[-1] == (15, long[1], long[0], None) and info[-2][3] is not None
               and not any(x[0] == 15 and x[2] == long[0] for x in info[9:-1]))
        require((full and not compressed) == gap, "extra information")
        gaps += gap
    require(gaps == 16, "missing suffix")


def project(trace, rule, side):
    # At each arrival, separately reconstruct what A knows and when an
    # auditor has all five fields of each previous job and both current fields.
    chosen = "stop" if trace["choice"][rule] is True else "keep"
    jobs = [row[0] for row in trace["prefix"]+[trace[chosen][0]]]
    frames = []
    past = []
    received = 0
    for i, job in enumerate(jobs):
        t, wait, _, send, _, done, known = job
        local = tuple((t-a, w, s-a if s <= t else None, d-a if k <= t else None,
                       k-a if k <= t else None) for a, w, s, d, k in past)
        frames.append((t, local, wait, max(t, received)))
        past.append((t, wait, send, done, known))
        for field, event in enumerate((t, t, send, done, known)):
            seen = event if field < 2 else event+(i+field+side) % 5
            received = max(received, seen)
    return frames


def first_delta(rows, field):
    return next((i for i, row in enumerate(rows) if row[field] is False), None)


def trace_screens(traces):
    complete, partial, pending = 0, 0, 0
    for scenario in ("both", "none", "peer_only", "edge"):
        group = [row for row in traces if row["scenario"] == scenario]
        require(len(group) == 5, "witness count")
        for a, b in combinations(group, 2):
            pair = {a["mode"], b["mode"]}
            for rule in ("own", "peer", "either", "both"):
                left, right = project(a, rule, 0), project(b, rule, 1)
                final, early = [], []
                for i, (x, y) in enumerate(zip(left, right, strict=True)):
                    require(x[0] == y[0] <= 416, "arrival alignment")
                    seen = max(x[3], y[3])
                    cell = dict(id="job."+str(i+1), local=x[1] == y[1], action=x[2] == y[2], seen=seen)
                    final.append(cell)
                    # A conservative pre-check withholds the local comparison
                    # until the whole prefix is certified. Both waits are immediate.
                    early.append(cell.copy() if seen <= 416 else dict(cell, local=None, seen=None))
                    pending += seen > 416
                require(len(final) == 27, "decisions")
                old = render(early)
                require(screen_test.read_screen(old) == early, "partial view")
                require(screen_test.read_screen(render(final)) == final, "complete view")
                require(render(early) == old, "historical replay")
                partial += 1
                complete += 1
                diffs = first_delta(final, "local"), first_delta(final, "action")
                if pair == {"near", "far"}:
                    require(diffs == (None, None), "not distinguishable")
                if pair == {"short", "move"} and rule == "peer":
                    targets = dict(both=(14, 26), none=(None, None),
                                   peer_only=(14, 26), edge=(26, None))
                    require(diffs == targets[scenario], "first decision or action")
                    if scenario == "edge":
                        require(early[-1]["local"] is None and early[-1]["action"] is True,
                                "external gap and same action")
    require(complete == partial == 160 and 0 < pending <= 160, "audit screens")
    return pending


def negative_tests(traces):
    truth = audit_core.bare(list(audit.traces(4)))
    audit_core.compare(traces, truth, "record")
    # Each edit is to a separate in-memory copy. Require an exact mismatch location.
    for case in range(4):
        edited = deepcopy(traces)
        if case == 0:
            edited[1]["prefix"][13][0][1] = 2
            path = "1/prefix/13/0/1"
        elif case == 1:
            edited[8]["stop"][-1].pop()
            path = "8/stop/2"
        elif case == 2:
            edited[11]["local"][-1][-1] = 2
            path = "11/local/24/3"
        else:
            edited[1]["choice"]["peer"] = 1
            path = "1/choice/peer"
        try:
            audit_core.compare(edited, truth, "record")
        except ValueError as problem:
            require(problem.args[0][0] == "record/"+path, "mismatch location")
        else:
            raise AssertionError("accepted damaged evidence")


def main():
    module_tests()
    print("OK 12 unit tests, example, 8 cold screens, 52488 projections", flush=True)
    replay("dev.py", "dev.json")
    replay("holdout.py", "main.json")
    handoff_limits(False)
    handoff_limits(True)
    print("OK 128 and 2048 schedules per site, all edits, 1872 and 1856 upper bounds", flush=True)
    replay("boundary.py", "calibration.json", "dev")
    replay("boundary.py", "controls.json", "main", "traces.jsonl")
    rows = [json.loads(s) for s in data("traces.jsonl").splitlines()]
    missing = trace_screens(rows)
    print(f"OK 20 witnesses, 320 screens, {missing} provisional gaps, 2048 opposite pairs", flush=True)
    result = json.loads(replay("audit.py", "audit.json", "main"))
    require(result["total"] == 38730 and result["witnesses"] == 20, "audit size")
    negative_tests(rows)
    print("OK 38730 independent scalar checks, rejected four separate alterations", flush=True)
    print("OK")


if __name__ == "__main__":
    main()
