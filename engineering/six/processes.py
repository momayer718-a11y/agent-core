"""Pipe real commands through isolated workers. Physical durations remain synthetic."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def exchange(role):
    # Workers see only their own arrivals and completion times. No scoring channel.
    pause = 0
    while True:
        line = sys.stdin.readline()
        if not line:
            return
        at = json.loads(line)
        print(json.dumps([pause, at + pause]), flush=True)
        returned = json.loads(sys.stdin.readline())
        if role == "carry":
            pause = 2 if returned - at >= 4 else 0
        print(returned, flush=True)


def physical(left, right, length):
    free = 0
    ends = [None, None]
    start = [None, None]
    if left == right:
        free = left + 2
    sends = [left, right]
    for job in sorted((1, 0), key=sends.__getitem__):
        start[job] = max(sends[job], free)
        ends[job] = free = start[job] + (2 if job else length)
    return list(zip(start, ends, strict=True))


def replay(home, shift):
    cmd = [sys.executable, "-I", "-B", str(HERE / "processes.py"), "--worker"]
    workers = []
    log = []

    def put(child, x):
        print(json.dumps(x), file=child.stdin, flush=True)

    try:
        for side in ("carry", "direct"):
            workers.append(
                subprocess.Popen(
                    [*cmd, side],
                    cwd=home,
                    text=True,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                )
            )
        for i in range(1, 23):
            light = i == 21
            times = [12 * i - light, 12 * i + 5 * int(i <= 3 or (shift and i >= 15))]
            for child, x in zip(workers, times, strict=True):
                put(child, x)
            response = [json.loads(child.stdout.readline()) for child in workers]
            outcome = physical(response[0][1], response[1][1], 2 - light)
            row = []
            for j, child in enumerate(workers):
                start, end = outcome[j]
                put(child, end)
                actual = json.loads(child.stdout.readline())
                assert actual == end
                row.append([times[j], *response[j], start, end])
            log.append(row)
        for child in workers:
            child.stdin.close()
        assert all(child.wait(timeout=30) == 0 for child in workers)
    finally:
        for child in workers:
            if child.poll() is None:
                child.kill()
            child.wait()
            child.stdin.close()
            child.stdout.close()
    return log


def run(directory):
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1"}
    if (ROOT / "corework/contrast.py").exists():
        env["PYTHONPATH"] = str(ROOT)

    def call(*args, text=False):
        cmd = [sys.executable, "-B", "-m", "corework", *map(str, args)]
        raw = subprocess.check_output(cmd, cwd=directory, env=env, timeout=90)
        return raw if text else json.loads(raw)

    def write(name, contents):
        (directory / name).write_text(json.dumps(contents))

    cases = [replay(directory, shift) for shift in (False, True)]
    witness = json.loads((HERE / "load_hold.json").read_bytes())["stats"]["coupled"][
        "examples"
    ]["passed"]
    assert [r[20:] for r in cases] == witness["actual"]
    order = {s: [s + str(i) for i in range(1, 23)] for s in "AB"}
    events = []
    for arm, log in zip(("left", "right"), cases, strict=True):
        for n, pair in enumerate(log, 1):
            for s, (a, w, submit, _, done) in zip("AB", pair, strict=True):
                row = [a, w, submit, done, done]
                for kind, v in zip(
                    ("arrive", "wait", "send", "done", "known"), row, strict=True
                ):
                    delayed = (
                        arm == "right" and s == "A" and n == 21 and kind == "known"
                    )
                    seen = 280 if delayed else a if kind == "wait" else v
                    events.append(
                        {
                            "id": s + str(n),
                            "arm": arm,
                            "kind": kind,
                            "value": v,
                            "seen": seen,
                        }
                    )
    events.sort(key=lambda e: e["seen"])
    write("order.json", dict(order=order))
    write("case.json", dict(order=order, events=events))
    write("early.json", events[:-1])
    write("late.json", events[-1:])
    start = call("open-contrast", "ledger", "order.json")
    one = call(
        "extend-contrast",
        "ledger",
        "early.json",
        "--before",
        280,
        "--at",
        start["checkpoint"],
    )
    audit = ("audit-contrast", "ledger", "--focus", "A22")
    previous = call(*audit, "--check", one["checkpoint"])
    early = previous["view"]
    assert early["sides"]["A"]["local"]["state"] == "unknown"
    assert early["sides"]["A"]["action"]["id"] == "A22"
    assert early["received"] == 439
    before = call(*audit, "--check", one["checkpoint"], text=True)
    two = call(
        "extend-contrast",
        "ledger",
        "late.json",
        "--before",
        281,
        "--at",
        one["checkpoint"],
    )
    final = call(*audit, "--check", two["checkpoint"])
    assert before == call(*audit, "--check", one["checkpoint"], "--cut", 280, text=True)
    view = final["view"]
    assert view == call("contrast", "case.json", "--before", 281, "--focus", "A22")
    assert (
        not view["execution_authorized"]
        and view["complete"]
        and view["received"] == 440
    )
    a = view["sides"]["A"]
    assert a["relation"] == "together" and a["local"]["proved_at"] == 280
    assert a["action"]["proved_at"] == 264
    assert a["rows"][-1]["difference"] == {
        "from": "A21",
        "field": "done_after",
        "values": [4, 3],
    }
    return dict(
        workers=4,
        jobs=88,
        receipts=[439, 440],
        first="A22",
        available=[255, 254],
        action=264,
        certified=280,
        elapsed=a["rows"][-1]["difference"]["values"],
        wait=a["rows"][-1]["wait"],
        restored=True,
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--worker", choices=("carry", "direct"))
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    if args.worker:
        exchange(args.worker)
        raise SystemExit(0)
    with TemporaryDirectory() as tmp:
        result = run(Path(tmp))
    if args.check:
        assert result == json.loads((HERE / "processes.json").read_bytes())
        print("Separate workers and command-line recovery verified.")
    else:
        print(json.dumps(result, sort_keys=True, indent=2))
