"""Rebuild the small handoff and exercise real process exits and competing writers."""

import json
import subprocess as sp
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from corework import journal
from corework.guard import Guard
from corework.learner import fit
from corework.notices import render
from corework.watchbook import inspect_book, open_book, record

ORDER = ("east", "west", "north", "south")
KEYS = dict(zip(ORDER, "abcd"))


def make_reference():
    panel = dict.fromkeys(KEYS.values(), 20)
    samples = [{"tick": 0, "query": None, "values": dict(panel)}]
    for v in (9, 14, 10, 17, 8, 18):
        for query, k in KEYS.items():
            panel[k] = v
            samples.append(
                {"tick": len(samples), "query": query, "values": dict(panel)}
            )
    return {"samples": samples}


def panel(t, values):
    return [
        {"tick": t - 1, "seen": t - 1, "value": v, "source": k}
        for k, v in zip("abcd", values)
        if v is not None
    ]


def save(path, content):
    path.write_text(
        json.dumps(content, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )


def setup(directory):
    directory.mkdir(mode=0o700)
    book = directory / "book"
    ref = make_reference()
    old = fit(
        [{"run": r, "steps": [[q, "ready"] for q in ORDER]} for r in ("one", "two")],
        depth=0,
    )
    at = open_book(book, old, ref, confirm_return=True)["checkpoint"]
    for t, (query, values, outcome) in enumerate(
        zip(
            ORDER,
            [(14, 3, 14, 14), (15, 8, 15, 15), (15, 15, None, 14), (15, 14, 14, 18)],
            [None, "late", "ready", "ready"],
            strict=True,
        ),
        1,
    ):
        readings = panel(t, values)
        if t == 2:
            old_view = Guard(ref).scan(readings, t)
            assert {r["state"] for r in old_view["rows"]} == {"pass"}
            (directory / "snapshot.txt").write_text(
                "第 2 拍单次读数检查\n" + render(old_view["rows"]) + "\n",
                encoding="utf-8",
            )
        at = record(book, at, {"op": "prepare", "tick": t, "records": readings})[
            "checkpoint"
        ]
        name = f"job{t}"
        at = record(book, at, {"op": "advise", "query": query, "id": name})[
            "checkpoint"
        ]
        if outcome:
            at = record(
                book, at, {"op": "feedback", "id": name, "tick": t, "outcome": outcome}
            )["checkpoint"]
    (directory / "checkpoint.txt").write_text(at + "\n")
    save(
        directory / "arrival.json",
        {"op": "feedback", "tick": 5, "id": "job1", "outcome": "late"},
    )
    save(directory / "readings-6.json", panel(6, (15, 15, 14, 2)))
    return before(directory)


def before(directory):
    at = (directory / "checkpoint.txt").read_text().strip()
    x = inspect_book(directory / "book", check=at)
    assert x["seq"] == 12 and x["checkpoint"] == at and x["pending"] is None
    assert x["score"]["first"] == [1, 2] and x["first_error"]["verdict"] == "unresolved"
    assert [r["hold"] for r in x["decisions"]] == [False, True, True, False]
    assert [r["status"]["state"] for r in x["receipts"] if r["op"] == "advise"] == [
        "pass",
        "hold",
        "unknown",
        "pass",
    ]
    assert [r["frame"] for r in x["receipts"] if r["op"] == "prepare"][1]["details"][
        "west"
    ]["kind"] == "return_pending"
    return x


def after(directory, original):
    checked = inspect_book(directory / "book", check=original["checkpoint"])
    assert checked["seq"] == 14 and checked["receipts"][:12] == original["receipts"]
    assert (
        checked["score"]["first"] == [1]
        and checked["first_error"]["verdict"] == "missed"
    )
    assert checked["score"]["saved"] == checked["score"]["cost"] == 1
    assert checked["score"]["wrong"] == checked["score"]["correct"] == 2
    assert checked["score"]["pending"] == 0
    assert checked["stopped"] == {"west": "job2", "east": "job1"}
    assert checked["pending"]["before"] == 6
    rows = {r["query"]: r["state"] for r in checked["pending"]["rows"]}
    assert rows == {"east": "hold", "west": "hold", "north": "pass", "south": "hold"}
    commands = [
        r["event"]["command"]
        for r in journal.read(directory / "book" / "advice.sqlite")
    ]
    assert commands[-2:] == [
        {"op": "feedback", "id": "job1", "tick": 5, "outcome": "late"},
        {"op": "prepare", "tick": 6, "records": panel(6, (15, 15, 14, 2))},
    ]
    return {
        "before": [1, 2],
        "after": [1],
        "first_missed": True,
        "appended": 2,
        "retained": rows,
    }


WORKER = """
import sys,json,os
from corework import journal
from corework.watchbook import record
book,head,raw,kind = sys.argv[1:]
append = journal.append
def interrupt(*args):
    if kind=="early":
        os._exit(71)
    n=append(*args)
    if kind=="late":
        os._exit(72)
    return n
if kind=="race":
    assert sys.stdin.read(1)=="g"
else:
    journal.append=interrupt
try:
    receipt=record(book,head,json.loads(raw))
except ValueError:
    raise SystemExit(2)
print(receipt["checkpoint"])
"""


def launch(path, head, command, mode):
    return sp.Popen(
        [
            sys.executable,
            "-B",
            "-c",
            WORKER,
            str(path),
            head,
            json.dumps(command),
            mode,
        ],
        stdin=sp.PIPE,
        stdout=sp.PIPE,
        stderr=sp.PIPE,
        text=True,
    )


def finish(proc, signal=""):
    text, err = proc.communicate(input=signal, timeout=60)
    assert not err, err
    return proc.returncode, text.strip()


def race(book, head, commands):
    workers = [launch(book, head, c, "race") for c in commands]
    for p in workers:
        p.stdin.write("g")
        p.stdin.flush()
    return [finish(p) for p in workers]


def trial(root):
    path = root / "handoff"
    data = setup(path)
    book = path / "book"
    at = data["checkpoint"]
    update = json.loads((path / "arrival.json").read_bytes())
    assert finish(launch(book, at, update, "early")) == (71, "")
    assert before(path) == data
    assert finish(launch(book, at, update, "late")) == (72, "")
    assert inspect_book(book)["seq"] == 13
    retry = record(book, at, update)
    assert retry["replayed"] and retry["seq"] == 13
    try:
        record(book, at, {**update, "outcome": "ready"})
    except ValueError:
        pass
    else:
        raise AssertionError("accepted a changed retry")
    new_frame = {"op": "prepare", "tick": 6, "records": panel(6, (15, 15, 14, 2))}
    replay = race(book, retry["checkpoint"], [new_frame] * 4)
    assert (
        len(set(replay)) == 1
        and replay[0][0] == 0
        and replay[0][1] == inspect_book(book)["checkpoint"]
    )
    result = after(path, data)
    # Competing writers target a fresh, synthetic copy. It is not the visitor's book.
    second = root / "race"
    baseline = setup(second)
    conflict = race(
        second / "book",
        baseline["checkpoint"],
        [update, {**update, "outcome": "ready"}],
    )
    assert sorted(code for code, _ in conflict) == [0, 2]
    report = inspect_book(second / "book")
    assert report["seq"] == 13 and (0, report["checkpoint"]) in conflict
    winner = report["decisions"][0]["outcome"]
    assert report["score"]["first"] == ([1] if winner == "late" else [2])
    return {
        **result,
        "before_commit": 12,
        "after_commit": 13,
        "after_retry": 13,
        "same_writers": 4,
        "same_new_frames": 1,
        "different_writers": 2,
        "different_commits": 1,
    }


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    with TemporaryDirectory() as tmp:
        print(json.dumps(trial(Path(tmp)), sort_keys=True, indent=2))
