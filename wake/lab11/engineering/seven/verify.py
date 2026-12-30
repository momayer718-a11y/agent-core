"""Stand-alone, read-only verification. Python standard library only."""

from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))

import audit
import audit_core as core
from casebrief import render
import screen_test
import test_casebrief

LAUNCH = """import runpy, sys
sys.path.insert(0, ".")
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""
RECEIVE = """import json,sys
sys.path.insert(0, ".")
from transfer import Receiver
memory, old = json.loads(sys.stdin.readline())
worker = Receiver(memory, old[0] if old[1] > old[0] else 0)
for line in sys.stdin:
    decision = worker.receive(*json.loads(line))
    print(json.dumps([decision.hold, len(decision.live)]), flush=True)
"""


def check(ok, reason):
    if not ok:
        raise AssertionError(reason)


def read(name):
    return (ROOT/name).read_bytes()


def command(source):
    optimize = ["-O"] if sys.flags.optimize else []
    return [sys.executable, "-I", "-B", "-S", "-X", "utf8", *optimize, "-c", source]


def repeat(script, arg=None, dst=None, other=None):
    p = subprocess.run(command(LAUNCH)+[script]+([arg] if arg else []), input=b"",
                       capture_output=True, timeout=900, cwd=ROOT)
    check(p.returncode == 0, (script, p.stderr[-1200:]))
    check(p.stderr == (read(other) if other else b""), (script, "secondary output"))
    if dst:
        check(p.stdout == read(dst), (script, "result bytes"))
    return p.stdout


def interface():
    stream = StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_casebrief)
    result = unittest.TextTestRunner(stream=stream).run(suite)
    check(result.wasSuccessful() and not result.skipped and result.testsRun == 12, stream.getvalue())
    sample = screen_test.read_screen(repeat("example.py").decode("utf-8"))
    core.expect(sample, [
        dict(id="part.7", state="consistent", support=["prev.9", "prev.1"],
             against=[], pending=[], single=True),
        dict(id="part.2", state="ambiguous", support=["prev.4"], against=["prev.3"],
             pending=["prev.2"], single=None)])
    check(screen_test.run() == (8, 81000), "small projections")


def replay_one(row):
    # One fresh receiver gets a donor's local timestamps and two ordinary
    # warm-up durations. It must respond before the next frame is sent.
    packet = []
    for group in row["donor"]:
        a = group[0]
        tick = a[1]*3
        ages = core.SYMBOLS[int(row["cycle"][len(packet) % 6])]
        packet.append([tick, [tick-3*int(x) for x in ages], 3*(a[5]-a[3])])
    warm = [5*(a[5]-a[3]) for a, b, c in row["warm"][:2]]
    with subprocess.Popen(command(RECEIVE), cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True, encoding="utf-8") as child:
        child.stdin.write(json.dumps([packet, warm])+"\n")
        results = []
        for frame in row["frames"]:
            child.stdin.write(json.dumps(frame)+"\n")
            child.stdin.flush()
            answer = child.stdout.readline()
            check(answer, "missing reply")
            results.append(json.loads(answer))
        child.stdin.close()
        check(child.wait(timeout=60) == 0 and not child.stderr.read() and not child.stdout.read(),
              "unexpected receiver output")
    # Full packet above, including for the examples of what an edit would do.
    cycle = [core.SYMBOLS[int(x)] for x in row["cycle"]]
    _, counts, _, _, _ = core.execute(cycle, row["offset"])
    expected = [[0 if row["whole"] >> i & 1 else 5, int(n)] for i, n in enumerate(counts)]
    core.expect(results, expected, "response")


def brief(row, end, late):
    entries = []
    actions = [a[2] == 0 for a, b, c in row["chosen"]]
    for i, group in enumerate(row["candidates"][:end]):
        support, against, pending = [], [], []
        for j, (a, b, c) in enumerate(row["donor"]):
            if int(row["cycle"][j % 6]) not in group:
                continue
            label = "old."+str(j+1)
            # The external reviewer compares actual old A with the same
            # work held for a beat. None of these labels go to the receiver.
            if j == 3 and late:
                pending.append(label)
            elif a[5]-a[0] < 6:
                support.append(label)
            else:
                against.append(label)
        if pending or not group or (support and against):
            state = "ambiguous"
        else:
            state = "consistent" if support else "opposed"
        if not actions[i] or (i > 0 and actions[i-1]) or (i+1 < end and actions[i+1]):
            single = False
        else:
            single = True if 0 < i < end-1 else None
        if not late:
            check((state == "consistent") == actions[i], "evidence disagrees with applied action")
        entries.append(dict(id=f"work.{i+1}", state=state, support=support, against=against,
                            pending=pending, single=single))
    return entries


def displays(records):
    screens = rows = 0
    for row in records:
        replay_one(row)
        archive = []
        for n in range(1, 14):
            early = brief(row, n, True)
            text = render(early)
            core.expect(screen_test.read_screen(text), early)
            archive.append((early, text))
            screens += 1
            rows += n
        full = brief(row, 13, False)
        core.expect(screen_test.read_screen(render(full)), full)
        check(all(render(table) == text for table, text in archive), "edited original screen")
        screens += 1
        rows += len(full)
    check((screens, rows) == (98, 728), "screen count")
    by_tag = {r["tag"]: r for r in records}
    check(by_tag["twin_a"]["a_history"] == by_tag["twin_b"]["a_history"], "unequal histories")
    check(by_tag["twin_a"]["frames"] == by_tag["twin_b"]["frames"], "unequal observations")
    check(by_tag["twin_a"]["benefit"] & by_tag["twin_b"]["benefit"] == 0, "shared opportunity")
    check(brief(by_tag["again"], 4, True)[-1]["single"] is None, "unseen neighbor")
    check(brief(by_tag["again"], 5, False)[3]["single"] is True, "returned")
    check(brief(by_tag["again"], 4, True)[-1]["pending"] == ["old.4"], "pending receipt")
    return screens, rows


def more_evidence():
    # Evaluate each one-edge addition within the 64 already registered sets.
    # All displays and both clocks are equivalent by the checked permutations.
    count = 0
    for split in ("dev", "main"):
        for code in core.cycles(split):
            links = [edges for tag, n, edges in audit.contracts(code) if tag.startswith("keep")]
            for offset in range(6):
                actual, _, paths = audit.alternatives(code, offset)
                g = core.indicator(x in audit.SPEEDY for x in actual)
                decisions = [audit.try_path(x, paths)[0] for x in links]
                for k, current in enumerate(decisions):
                    for i in (1, 2, 3):
                        check(not current[i] & ~g, "unsafe on a correct fragment")
                    for bit in range(6):
                        if not k & 1 << bit:
                            new = decisions[k | 1 << bit]
                            check(all(not current[i] & ~new[i] for i in (1, 2, 3)), "lost safe use")
                            count += 1
    check(count == 138240, "edge-addition count")
    return count


def altered(records):
    # Damage only in-memory copies. Test type as well as value and exact location.
    for key, path, replacement in [
        ("unresolved", ("receipts", 3), 15),
        ("twin_b", ("frames", 0, 1, 0), 0),
        ("missing", ("actions", "strict"), False),
        ("split", ("chosen", 2, 2, 5), -1),
        ("again", ("offset",), False),
        ("reordered", ("candidates", 1), []),
    ]:
        original = next(x for x in records if x["tag"] == key)
        edited = deepcopy(original)
        cursor = edited
        for k in path[:-1]:
            cursor = cursor[k]
        cursor[path[-1]] = replacement
        try:
            core.expect(edited, original, key)
        except ValueError as error:
            check(error.args[0][0] == key+"/"+"/".join(map(str, path)), "wrong rejection location")
        else:
            raise AssertionError("accepted an alteration")


def main():
    interface()
    print("OK 12 unit tests, example, 8 cold screens, 81000 projections", flush=True)
    for name in ("dev", "main"):
        repeat("study.py", name, name+".json", name+".csv")
    print("OK 864 and 7776 sites, 11 policies, paired three-party costs", flush=True)
    repeat("boundary.py", "dev", "calibration.json")
    repeat("boundary.py", "main", "controls.json", "traces.jsonl")
    records = [json.loads(line) for line in read("traces.jsonl").splitlines()]
    displays(records)
    altered(records)
    print("OK 7 streamed replays, 98 screens, 728 rows, rejected six alterations", flush=True)
    result = json.loads(repeat("audit.py", "main", "audit.json"))
    check(result["scalars"] == 19721 and result["cells"] == 146880, "audit coverage")
    additions = more_evidence()
    print(f"OK 19721 scalars, 146880 table cells, {additions} single-edge additions", flush=True)
    print("OK")


if __name__ == "__main__":
    main()
