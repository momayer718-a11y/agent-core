"""Serial, batched, reveal-after-advice synthetic runs. Writes only to stdout."""

from hashlib import sha256
from itertools import islice
import json
from pathlib import Path
import subprocess
import sys

from plant import GATES, LABELS, calibrate, development, events
from score import cohort, examine, require, update, validate


def encode(x):
    return (json.dumps(x, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")


def groups(seq, limit=120):
    it = iter(seq)
    while group := list(islice(it, limit)):
        yield group


def send(proc, log, msg):
    wire = encode(msg)
    log.update(b"I" + wire)
    proc.stdin.write(wire)
    proc.stdin.flush()
    reply = proc.stdout.readline()
    require(reply.endswith(b"\n"), "missing pre-request receipt")
    log.update(b"P" + reply)
    return json.loads(reply)


def collect(proc, engine, labels, start, cases, length):
    log = sha256()
    calibration = calibrate(engine, labels)
    methods, old = send(proc, log, ["new", calibration, len(cases)])
    require(old == [1, 1], "frozen deliveries")
    codes, lookup = [], {}
    pending = [[] for _ in cases]
    histories = [[] for _ in cases]
    for i in range(length):
        cutoff = 4 * i
        inbox = []
        for j, queue in enumerate(pending):
            incoming = [e for e in queue if e[3] < cutoff]
            inbox.append(sorted(incoming, key=lambda e: (e[3], e[0], e[1])))
            pending[j] = [e for e in queue if e[3] >= cutoff]
        decisions = send(proc, log, ["before", cutoff, inbox])
        require(len(decisions) == len(cases), "missing track")
        # Finish recording the entire batch before drawing ANY next request.
        notices = []
        for d in decisions:
            require(len(d) == 7 + 2 * len(methods), "incomplete forecast")
            key = tuple(d)
            if key not in lookup:
                lookup[key] = len(codes)
                codes.append(d)
            notices.append(lookup[key])
        for j, world in enumerate(cases):
            row = world.advance(i)
            histories[j].append(row + [notices[j]])
            pending[j].extend(events(i, row, labels))
        log.update(b"R" + encode([r[-1] for r in histories]))
    return dict(start=start, calibration=calibration, old=old, methods=methods, codes=codes,
                sha256=log.hexdigest(), tracks=[]), histories


def experiment(engine, cases, *, worker="observer.py", length=9, labels=LABELS, gate_names=GATES):
    command = [sys.executable, "-IBS", "-c",
               "import runpy,sys; sys.path.insert(0,'.'); runpy.run_path(sys.argv[1],run_name='__main__')",
               worker]
    batches, result, start = [], {}, 0
    with subprocess.Popen(command, cwd=Path(__file__).resolve().parent,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        for batch in groups(cases):
            record, logs = collect(proc, engine, labels, start, batch, length)
            methods = record["methods"]
            for world, rows in zip(batch, logs, strict=True):
                args = examine(rows, record["codes"], methods, record["old"], world.gate)
                clock, times, decisions, details = args
                record["tracks"].append([world.gate, clock, times, rows])
                names = ["all", "error" if clock[0] else "clean", gate_names[world.gate]]
                if clock[4] is None:
                    names.append("synchronous")
                for key in names:
                    if key not in result:
                        result[key] = cohort(methods)
                    update(result[key], rows, clock, decisions, details, times)
            batches.append(record)
            start += len(batch)
        proc.stdin.close()
        require(not proc.stdout.read() and proc.wait() == 0, "observer failure")
    require(result["all"]["runs"] == sum(result.get(k, {}).get("runs", 0) for k in ("clean", "error")),
            "outcome group")
    require(result["all"]["runs"] == sum(result.get(k, {}).get("runs", 0) for k in gate_names), "gate group")
    for counts in result.values():
        validate(counts)
    return dict(engine=engine, length=length, gates=gate_names, groups=result), batches


def parts(batches):
    data = bytearray()
    for batch in batches:
        line = encode(batch)
        require(len(line) < 3_000_000, "oversize batch")
        if data and len(data) + len(line) > 2_800_000:
            yield bytes(data)
            data.clear()
        data.extend(line)
    if data:
        yield bytes(data)


def first(engine):
    result, records = experiment(engine, development(engine))
    require(result["groups"]["all"]["runs"] == 12960, "development size")
    return result, records


def output(result, records, args):
    if not args:
        print(json.dumps(result, indent=2, sort_keys=True))
    elif args == ["--records"]:
        for part in parts(records):
            sys.stdout.buffer.write(part)
    else:
        raise SystemExit("expected --records or no second argument")


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("queue", "heat"):
        raise SystemExit("supply queue or heat")
    output(*first(sys.argv[1]), sys.argv[2:])
