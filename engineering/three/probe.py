"""Independent timing audit and finite reachability check. No tuning or extra samples."""

import json
import subprocess
import sys
from collections import Counter, deque
from fractions import Fraction
from pathlib import Path

from control import sums
from worlds import FAMILIES, SIZE, Machine, reference

HERE = Path(__file__).resolve().parent
WORKER = """
import json,sys
sys.path.insert(0,sys.argv[1])
from corework.returning import ReturnGuard
for line in sys.stdin:
    msg=json.loads(line)
    if "samples" in msg:
        detector=ReturnGuard(msg)
        print(json.dumps(detector.info["groups"]),flush=True)
    else:
        frame=detector.scan(msg[1],msg[0])
        print(json.dumps({r["query"]:r["state"] for r in frame["rows"]}),flush=True)
"""


def exchange(process, msg):
    print(json.dumps(msg, separators=(",", ":")), file=process.stdin, flush=True)
    reply = process.stdout.readline()
    assert reply
    return json.loads(reply)


def check_family(family, process, expected):
    counts = Counter()
    for seed in range(28101, 28229):
        wiring = exchange(process, reference(family, seed))
        m = Machine(family, seed)
        width = 1 if family == "store" else 2
        assert all(
            wiring[q] == sorted(m.x[i * width : (i + 1) * width])
            for i, q in enumerate(m.q)
        )
        sequence = m.field("wear")
        values = m.panel()
        signals = set()
        wrong = set()
        jobs = []
        for i in range(SIZE):
            records = [
                {"source": k, "value": v, "tick": i, "seen": i}
                for k, v in values.items()
            ]
            marked = exchange(process, [i + 1, records])
            assert set(marked) == set(m.q) and set(marked.values()) <= {"pass", "hold"}
            signals.update((q, i) for q, v in marked.items() if v == "hold")
            # Only after the child replied can the generator choose this request.
            query, answer, values = next(sequence)
            jobs.append(query)
            if answer != "ready":
                wrong.add(i)
        counts.update(sums(jobs, wrong, signals, set()))
    assert set(expected) - set(counts) == {"extra", "overlap"}
    assert all(Fraction(expected[k]) == v for k, v in counts.items())
    return {
        k: counts[k] for k in ["episodes", "jobs", "hit", "early", "cost", "remaining"]
    }


def store_bound():
    """The widest normal interval and smallest possible return level give least protection.

    Explore all reachable no-mismatch local histories through the first short
    delivery. Arbitrary other-site visits leave this station unchanged.
    """
    start = (20, 0, True, False, False)
    queue = deque([start])
    visited = {start}
    tested = bad = 0
    while queue:
        left, last, large, worn, warning = queue.popleft()
        for loss in range(1 if worn else 0, 4):
            available = min(20, left + max(0, last - loss))
            for amount in range(10, 13) if large else range(2, 7):
                tested += 1
                if available < amount:
                    assert large and warning
                    bad += 1
                    continue
                now = available - amount
                active = now < 8 or (warning and now < 14)
                key = now, amount, not large, worn or loss > 0, active
                if key not in visited:
                    visited.add(key)
                    queue.append(key)
    assert bad
    return {"states": len(visited), "edges": tested, "first_short_edges": bad}


def press_bound():
    checked = 0
    for previous in range(9):
        for move in (1, 2):
            for right in (-1, 0, 1):
                if previous + move + right <= 7:
                    continue
                for a in (-1, 0, 1):
                    for b in (-1, 0, 1):
                        if abs(previous + b) <= 7:
                            assert abs(previous + b - a) > 2
                            checked += 1
    assert checked
    return checked


def audit():
    result = {"store_bound": store_bound(), "press_cases": press_bound()}
    published = json.loads((HERE / "transfer.json").read_bytes())
    with subprocess.Popen(
        [sys.executable, "-I", "-B", "-u", "-c", WORKER, str(HERE.parents[1])],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    ) as process:
        try:
            for f in FAMILIES:
                result[f] = check_family(
                    f, process, published[f]["data"]["wear"]["return"]
                )
        finally:
            process.stdin.close()
        assert process.wait(timeout=30) == 0
    return result


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    print(json.dumps(audit(), sort_keys=True, indent=2))
