"""The host records a batch of decisions before revealing any current job."""

from hashlib import sha256
from itertools import islice
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory, TemporaryFile

import press
from records import table
from watch import METHODS


def exchange(proc, message):
    proc.stdin.write(message + "\n")
    proc.stdin.flush()
    answer = proc.stdout.readline()
    if not answer.endswith("\n"):
        raise ValueError("interrupted observer")
    return answer[:-1]


def store(stream, message):
    record = (message + "\n").encode("ascii")
    if stream.write(record) != len(record):
        raise ValueError("incomplete write")


def play(proc, batch, methods):
    n, size = len(batch), len(methods)
    if exchange(proc, "N" + str(n)) != "ok":
        raise ValueError("reset failed")
    with TemporaryFile(mode="w+b", buffering=0) as journal:
        for i in range(0, len(batch[0]["wire"]), 5):
            decisions = exchange(proc, "P")
            if len(decisions) != n*size or set(decisions) - set("abAB.!"):
                raise ValueError("bad answers")
            store(journal, "P" + decisions)
            jobs = "Q" + "".join(row["wire"][i] for row in batch)
            store(journal, jobs)
            if exchange(proc, jobs) != "ok":
                raise ValueError("requests rejected")
            signals = "R" + "".join(row["wire"][i+1:i+5] for row in batch)
            store(journal, signals)
            if exchange(proc, signals) != "ok":
                raise ValueError("readings rejected")
        journal.seek(0)
        contents = journal.read()
    lines = contents.decode("ascii").splitlines()
    raw = [line[1:] for line in lines[::3]]
    for j, row in enumerate(batch):
        reading = "".join(q[1+j] + r[1+4*j:5+4*j] for q, r in zip(lines[1::3], lines[2::3]))
        if reading != row["wire"]:
            raise ValueError("record mismatch")
    output = [dict(run=row["run"], **{key: "".join(p[j*size+k] for p in raw)
                                       for k, key in enumerate(methods)}) for j, row in enumerate(batch)]
    receipt = dict(start=batch[0]["run"], n=n, digest=sha256(contents).hexdigest())
    return output, receipt


def observe(inputs, profile, added):
    scripts = ["watch.py"] + (["revision.py"] if added else [])
    methods = METHODS + tuple(added)
    choices = []
    batches = []
    with TemporaryDirectory() as empty:
        for script in scripts:
            (Path(empty) / script).write_bytes(Path(script).read_bytes())
        with subprocess.Popen([sys.executable, "-B", "-E", "-S", scripts[-1]], cwd=empty,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              text=True, encoding="ascii") as child:
            child.stdin.write(json.dumps(profile) + "\n")
            rows = iter(inputs)
            while part := list(islice(rows, 384)):
                result, receipt = play(child, part, methods)
                choices.extend(result)
                batches.append(receipt)
            child.stdin.close()
            if child.stdout.read() or child.wait():
                raise ValueError("observer exit")
    return table(choices), table(batches)


def run(words, stage, added=()):
    model = json.loads(Path("frozen.json").read_bytes())
    cases = list(press.book(words))
    outputs = {stage + "_work.csv": table(cases)}
    for kind in press.RETURNS:
        tag = stage + "_" + kind
        inputs = list(press.streams(cases, kind, bool(added)))
        outputs[tag + "_wire.csv"] = table(inputs)
        outputs[tag + "_pre.csv"], outputs[tag + "_log.csv"] = observe(inputs, model[kind], added)
    return outputs
