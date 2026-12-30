"""Store each decision before sending the corresponding request or feedback."""

from hashlib import sha256
from itertools import islice
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory, TemporaryFile

from files import table
from observer import MASKS
from plant import CHANGES, START, SYSTEMS, Plant

BATCH = 512


def schedule(words):
    for word in words:
        for kind in SYSTEMS:
            for change, port in CHANGES:
                yield word, kind, change, port


def ask(child, text):
    child.stdin.write(text + "\n")
    child.stdin.flush()
    response = child.stdout.readline()
    if not response:
        raise ValueError("no response to " + text[:1])
    return response.rstrip("\n")


def append(stream, op, payload):
    record = (op + payload + "\n").encode("ascii")
    if stream.write(record) != len(record):
        raise ValueError("short record")


def play(child, cases, names, motion):
    n = len(cases)
    if ask(child, "N" + str(n)) != "ok":
        raise ValueError("reset failed")
    plants = [Plant(k, mode, port) for _, k, mode, port in cases]
    ticks = len(START) + len(cases[0][0])
    columns = []
    # The observer is in a different directory. This file is held by the host.
    with TemporaryFile(mode="w+b", buffering=0) as journal:
        for t in range(ticks):
            before = ask(child, "P")
            if len(before) != len(names) * n or set(before) - set("01234567"):
                raise ValueError("invalid early masks")
            append(journal, "P", before)
            request = "".join((START + case[0])[t] for case in cases)
            append(journal, "Q", request)
            current = ask(child, "Q" + request)
            if len(current) != n * 2:
                raise ValueError("invalid on-arrival decision")
            append(journal, "S", current)
            returns = [unit.tick(x, t >= len(START), t + 1 == ticks)
                       for unit, x in zip(plants, request, strict=True)]
            feedback = "".join(c + str(mark) + (str(p) if motion else "")
                               for c, mark, p in returns)
            append(journal, "R", feedback)
            if ask(child, "R" + feedback) != "ok":
                raise ValueError("feedback not accepted")
            columns.append((before, request, current, feedback))
        journal.seek(0)
        original = journal.read()
    return columns, sha256(original).hexdigest()


def part(columns, column, offset):
    return "".join(row[column][offset] for row in columns)


def project(columns, cases, offset, names, motion, outputs):
    first = len(START)
    width = 2 + int(motion)
    for i, (_, kind, change, target) in enumerate(cases):
        key = offset + i
        masks = {k: part(columns, 0, i * len(names) + j) for j, k in enumerate(names)}
        requests = part(columns, 1, i)
        proposed = part(columns, 2, i * 2)
        onsite = part(columns, 2, i * 2 + 1)
        seen = {"visible": part(columns, 3, i * width),
                "clear": part(columns, 3, i * width + 1)}
        if motion:
            seen["motion"] = part(columns, 3, i * width + 2)
        word = {"requests": requests, "old": proposed, "site": onsite}
        warm = {k: v[:first] for k, v in {**masks, **word, **seen}.items()}
        if not outputs["start"]:
            outputs["start"].append(warm)
        if outputs["start"][0] != warm:
            raise ValueError("warm work differs across deployments")
        outputs["pre"].append(dict(case=key, **{k: masks[k][first:] for k in MASKS}))
        if motion:
            outputs["added"].append(dict(case=key, **{k: masks[k][first:] for k in names[len(MASKS):]}))
        outputs["at"].append(dict(case=key, **{k: v[first:] for k, v in word.items()}))
        outputs["seen"].append(dict(case=key, kind=kind, change=change, target=target,
                                    **{k: v[first:] for k, v in seen.items()}))


def run(words, stage, model, added=()):
    motion = bool(added)
    names = MASKS + tuple(added)
    inputs = iter(schedule(words))
    fields = ["start", "pre", "at", "seen", "batches"] + (["added"] if motion else [])
    outputs = {field: [] for field in fields}
    with TemporaryDirectory() as blank:
        scripts = ["cadence.py", "observer.py"] + (["extension.py"] if motion else [])
        for name in scripts:
            (Path(blank) / name).write_bytes(Path(name).read_bytes())
        with subprocess.Popen([sys.executable, "-B", "-E", "-S", scripts[-1]], cwd=blank,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              text=True, encoding="ascii") as child:
            child.stdin.write(json.dumps(json.loads(model)) + "\n")
            offset = 0
            while cases := list(islice(inputs, BATCH)):
                columns, digest = play(child, cases, names, motion)
                outputs["batches"].append(dict(offset=offset, runs=len(cases), digest=digest))
                project(columns, cases, offset, names, motion, outputs)
                offset += len(cases)
            child.stdin.close()
            if child.stdout.read() or child.wait() != 0:
                raise ValueError("observer exit")
    return {stage + "_" + key + ".csv": table(items) for key, items in outputs.items()}
