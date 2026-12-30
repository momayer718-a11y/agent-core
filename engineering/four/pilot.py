"""Offline two-producer trial. Capture once, replay the order without clock values."""

import argparse
import json
import os
import random
import struct
import subprocess
import sys
import tempfile
import time
import zlib
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
if (HERE.parents[1] / "corework/trace.py").exists():
    sys.path.insert(0, str(HERE.parents[1]))
from corework.trace import trace  # noqa: E402

PACKET = struct.Struct("!QQ")
N = 6


def worker():
    lane, external, local = map(int, sys.argv[2:])
    data = random.Random(402).randbytes(65536 * 3)
    print("ready", flush=True)
    for command in sys.stdin:
        out, weights = json.loads(command)
        fd = external if out else local
        released = []
        assert len(weights) == N
        for weight in weights:
            raw = PACKET.pack(lane, time.monotonic_ns())
            assert os.write(fd, raw) == len(raw)
            work = zlib.compress(data[: 65536 * weight], level=3)
            assert work
            released.append(time.monotonic_ns())
        print(json.dumps(released), flush=True)


def read_batch(fd):
    data = b""
    while len(data) < N * PACKET.size:
        part = os.read(fd, N * PACKET.size - len(data))
        if not part:
            raise RuntimeError("short transmission")
        data += part
    packets = list(PACKET.iter_unpack(data))
    senders = {s for s, t in packets}
    assert len(senders) == 1
    return senders.pop(), [t for s, t in packets]


def capture():
    pipes = [os.pipe(), os.pipe()]
    writers = tuple(w for r, w in pipes)
    processes = []
    samples = []
    try:
        for lane in (0, 1):
            cmd = [
                sys.executable,
                "-B",
                str(HERE / "pilot.py"),
                "worker",
                str(lane),
                *map(str, writers),
            ]
            processes.append(
                subprocess.Popen(
                    cmd,
                    pass_fds=writers,
                    text=True,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                )
            )
        assert all(p.stdout.readline() == "ready\n" for p in processes)
        for family in ("same", "varied"):
            for index in range(32):
                rng = random.Random(96600 + index)
                sizes = [
                    [2] * N
                    if family == "same"
                    else [rng.randint(1, 3) for _ in range(N)]
                    for _ in range(2)
                ]
                for swap in (0, 1):
                    source = swap ^ (index % 2)
                    start = (index // 2) % 2
                    for lane in (start, 1 - start):
                        command = json.dumps([source == lane, sizes[lane]]) + "\n"
                        processes[lane].stdin.write(command)
                        processes[lane].stdin.flush()
                    returns = [json.loads(p.stdout.readline()) for p in processes]
                    arrivals = [read_batch(reader) for reader, w in pipes]
                    assert [s for s, _ in arrivals] == [source, 1 - source]
                    for sender, stamps in arrivals:
                        assert all(
                            a <= b for a, b in zip(stamps, returns[sender], strict=True)
                        )
                    observed = [arrivals[0][1], *returns]
                    clock = sorted(set().union(*map(set, observed)))
                    order = [
                        "".join(
                            tag * seq.count(t)
                            for tag, seq in zip("XAB", observed, strict=True)
                        )
                        for t in clock
                    ]
                    samples.append(
                        dict(
                            family=family,
                            first=start,
                            external=arrivals[0][0],
                            order=order,
                        )
                    )
    finally:
        for p in processes:
            p.stdin.close()
            p.stdout.close()
            if p.poll() is None:
                p.wait(timeout=30)
        for rd, wr in pipes:
            os.close(rd)
            os.close(wr)
    assert all(p.returncode == 0 for p in processes)
    return samples


def build(order, names=("A", "B"), remove=None):
    events = []
    for t, group in enumerate(order):
        for letter in group:
            key = f"e{len(events)}"
            if letter == "X":
                events.append(dict(id=key, op="take", tick=t, seen=t))
            else:
                line = names["AB".index(letter)]
                events.append(dict(id=key, op="release", source=line, tick=t, seen=t))
    for i, s in enumerate(names):
        if i == remove:
            events.remove(next(e for e in events if e.get("source") == s))
        else:
            events.append(dict(id="end" + s, op="seal", source=s, tick=50, seen=50))
    events.append(dict(id="seen", op="close", tick=50, seen=50))
    return dict(windows={s: [0, 18] for s in names}, events=events)


def feasible(order, letter):
    # Six uses, six returns on each lane and no upper-bound exclusions.
    # Any prefix with more releases than uses rules out that lane.
    credit = 0
    for group in order:
        credit += group.count("X") - group.count(letter)
        if credit < 0:
            return False
    assert credit == 0
    return True


def replay(observations, cli=None):
    assert len(observations) == 128
    counts = {family: Counter() for family in ("same", "varied")}
    balance = Counter()
    with tempfile.TemporaryDirectory() as f:
        path = Path(f) / "case.json"
        for n, sample in enumerate(observations):
            family = sample["family"]
            truth = sample["external"]
            balance[family, truth, sample["first"]] += 1
            order = sample["order"]
            assert family in counts and truth in (0, 1)
            assert sorted("".join(order)) == sorted("ABX" * 6) and all(order)
            expected = [letter for letter in "AB" if feasible(order, letter)]
            case = build(order)
            view = trace(case, 51, max_lag=8)
            if cli is not None:
                path.write_text(json.dumps(case), encoding="utf-8")
                result = subprocess.check_output(
                    [cli, "trace", path, "--before", "51", "--max-lag", "8"],
                    cwd=f,
                    timeout=60,
                )
                assert view == json.loads(result)
            assert view["fixed"]["sources"] == view["lag_check"]["sources"] == expected
            assert view["complete"] and not view["execution_authorized"]
            swapped = trace(build(order, ("Z", "C")), 51, max_lag=8)
            assert swapped["fixed"]["sources"] == sorted(
                "ZC"["AB".index(k)] for k in expected
            )
            reduced = trace(build(order, remove=truth), 51, max_lag=8)
            assert (
                reduced["fixed"]["state"] == "incomplete"
                and not reduced["lag_check"]["survives"]
            )
            c = counts[family]
            c["runs"] += 1
            c["retained_after_removal"] += int(reduced["lag_check"]["survives"])
            if len(expected) == 1:
                c["unique"] += 1
                assert view["lag_check"]["survives"]
                side = "AB".index(expected[0])
                c["wrong"] += side != truth
                c["wrong_if_swapped"] += side == truth
            elif expected:
                c["unresolved"] += 1
            else:
                c["conflict"] += 1
    assert len(balance) == 8 and set(balance.values()) == {16}
    return counts


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable assertions")
    if sys.argv[1:2] == ["worker"]:
        worker()
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        group = parser.add_mutually_exclusive_group(required=True)
        group.add_argument(
            "--capture", action="store_true", help="new timing sample, POSIX only"
        )
        group.add_argument(
            "--replay", type=Path, help="score a separately captured JSON array"
        )
        group.add_argument(
            "--check", action="store_true", help="reproduce the released ordinal sample"
        )
        parser.add_argument(
            "--installed",
            type=Path,
            help="also invoke an installed core on every replayed case",
        )
        args = parser.parse_args()
        binary = str(args.installed.resolve(strict=True)) if args.installed else None
        if args.capture:
            print(json.dumps(capture(), separators=(",", ":")))
        elif args.replay:
            cases = json.loads(args.replay.read_bytes())
            print(
                json.dumps(
                    dict(counts=replay(cases, binary), observations=cases),
                    ensure_ascii=True,
                    separators=(",", ":"),
                    sort_keys=True,
                )
            )
        else:
            files = json.loads((HERE / "pilot.json").read_bytes())
            assert replay(files["observations"], binary) == files["counts"]
            print(
                "Recorded pipe orders, all candidates and every missing-record control match"
            )
