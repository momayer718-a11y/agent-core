"""Offline host. Only the panel object crosses the observer's process boundary."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile

from dynamics import BATCHES, PANELS, observations, parameters
from reference import check, table

HERE = Path(__file__).resolve().parent
SOURCES = ("dynamics.py", "observe.py", "reference.py", "measure.py", "run.py", "calibrate.py")


def pack(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def frozen():
    return {name: sha((HERE / name).read_bytes()) for name in SOURCES}


@contextmanager
def observer(room):
    assert not list(room.iterdir())
    with subprocess.Popen([sys.executable, "-I", "-S", "-B", str(HERE / "observe.py")],
                          cwd=room, env={}, text=True, encoding="utf-8",
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as p:
        try:
            yield p
        finally:
            p.stdin.close()
            extra = p.stdout.read()
            assert p.wait() == 0 and not extra and not list(room.iterdir())


def query(p, panels):
    message = pack(panels)
    assert set(panels) <= set(PANELS)
    print(message, file=p.stdin, flush=True)
    reply = p.stdout.readline()
    assert reply
    return json.loads(reply)


def classify(room, inputs, reverse=False):
    order = list(range(len(inputs)))
    random.Random(919).shuffle(order)
    if reverse:
        order.reverse()
    answers = [None] * len(inputs)
    with observer(room) as p:
        for i in order:
            obj = inputs[i]
            assert len(obj) == 17 and set(obj) == set(PANELS)
            assert all(len(x) == 3 and all(type(v) is int and 0 <= v < 4 for v in x) for x in obj.values())
            answers[i] = query(p, obj)
    return answers


def batch(number, folder):
    if not __debug__:
        raise SystemExit("Enable assertions")
    assert frozen() == json.loads((HERE / "freeze.json").read_bytes())
    assert number in (1, 2, 3, 4)
    folder.mkdir(mode=0o700)
    room = folder / "empty"
    room.mkdir(mode=0o700)
    records = []
    for code in BATCHES[number-1]:
        for values in parameters():
            panels, audit = observations(code, values)
            records.append(dict(mechanism=code, params=list(values), answers=panels, host=audit))
    # Persist exactly the anonymized projections for a file-integrity check.
    visible = folder / "panels.json"
    visible.write_text(pack([r["answers"] for r in records]))
    visible.chmod(0o400)
    def snapshot():
        return visible.stat().st_mode, visible.stat().st_mtime_ns, sha(visible.read_bytes())
    before = snapshot()
    for i in (1, 2):
        output = classify(room, json.loads(visible.read_bytes()), reverse=(i == 2))
        (folder / f"pass{i}.json").write_text(pack(output))
        assert snapshot() == before
    assert (folder / "pass1.json").read_bytes() == (folder / "pass2.json").read_bytes()
    for record, result in zip(records, output, strict=True):
        record["observer"] = result
    raw = "".join(pack(row)+"\n" for row in records).encode()
    (folder / "rows.jsonl").write_bytes(raw)
    normalized = [json.loads(line) for line in raw.splitlines()]
    for r in normalized:
        check(r)
    from measure import aggregate
    summary = aggregate(normalized)
    assert summary["relay_tests"] == table(normalized)
    info = dict(batch=number, passes=2, panel_sha256=before[2], rows_sha256=sha(raw), **summary)
    (folder / "counts.json").write_text(json.dumps(info, indent=2, sort_keys=True)+"\n")
    return info


if __name__ == "__main__":
    n, dest = sys.argv[1:]
    info = batch(int(n), Path(dest))
    print(pack({k: v for k, v in info.items() if k != "mechanisms"}))
