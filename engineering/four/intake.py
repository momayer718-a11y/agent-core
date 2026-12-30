"""Run the receiver case and actual local write conflicts without prior files."""

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
if (HERE.parents[1] / "corework/trace.py").exists():
    sys.path.insert(0, str(HERE.parents[1]))
from corework.tracebook import extend_trace, inspect_trace, open_trace  # noqa: E402


def row(op, key, tick, source=None, late=None):
    value = dict(op=op, id=key, tick=tick, seen=tick if late is None else late)
    if source is not None:
        value["source"] = source
    return value


def fixture():
    rules = {"elm": [2, 4], "fir": [1, 3], "oak": [2, 4]}
    entries = [row("take", f"q{i + 1}", t) for i, t in enumerate((1, 2, 3, 8))]
    for src, key, times in (
        ("elm", "e", (4, 6, 10, 11)),
        ("fir", "f", (3, 4, None, 10)),
        ("oak", "o", (4, 5, 6, 7)),
    ):
        entries.extend(
            row("release", key + str(i + 1), t, src)
            for i, t in enumerate(times)
            if t is not None
        )
    entries.extend(
        [
            row("seal", "elm12", 12, "elm"),
            row("seal", "oak12", 12, "oak"),
            row("seal", "fir4", 4, "fir", 13),
            row("close", "q13", 13),
        ]
    )
    late = [
        row("release", "f3", 5, "fir", 14),
        row("seal", "fir15", 15, "fir"),
        row("close", "q15", 15),
    ]
    return rules, sorted(entries, key=lambda v: v["seen"]), late


def refuse(f, *a, **kw):
    try:
        f(*a, **kw)
    except ValueError:
        return
    raise AssertionError("unexpectedly accepted")


def receive(folder):
    book = folder / "series"
    rules, start, news = fixture()
    a = open_trace(book, rules)
    b = extend_trace(book, a["checkpoint"], start, 14)
    prev = inspect_trace(book, check=b["checkpoint"], focus="q3")
    assert prev["view"]["fixed"]["state"] == "incomplete"
    assert prev["view"]["fixed"]["sources"] == ["fir"]
    older = shutil.copytree(book, folder / "previous")
    c = extend_trace(book, b["checkpoint"], news, 16)
    assert not c["replayed"]
    newer = inspect_trace(book, check=c["checkpoint"], focus="q3")
    assert newer["timeline"]["candidate_history"]["first"] == 14
    assert newer["timeline"]["first_complete_singleton"] == 16
    assert newer["view"]["fixed"]["sources"] == ["fir"]
    assert newer["view"]["fixed"]["rejected"]["elm"] == dict(
        takes=["q1", "q2", "q3"], required=3, available=2, by_source={"elm": 2}
    )
    assert newer["view"]["fixed"]["rejected"]["oak"]["takes"] == ["q4"]
    possibilities = newer["view"]["mixed"]["alternatives"]
    releases = newer["view"]["visible"]["releases"]
    uses = newer["view"]["visible"]["takes"]
    assert set(possibilities) == set(rules)
    for source, proof in possibilities.items():
        assert set(proof) == set(uses) and proof["q3"]["source"] == source
        assert len({v["release"] for v in proof.values()}) == 4
        for q, entry in proof.items():
            lane, t = releases[entry["release"]]
            lo, hi = rules[lane]
            assert entry["source"] == lane and lo <= t - uses[q] <= hi
    refuse(inspect_trace, older, check=c["checkpoint"])
    refuse(inspect_trace, book, check=c["checkpoint"], cut=14)
    refuse(inspect_trace, book, check=a["version"])
    refuse(extend_trace, book, b["checkpoint"], news[:-1], 16)
    refuse(extend_trace, book, a["checkpoint"], [], 17)
    assert extend_trace(book, b["checkpoint"], news, 16) == {**c, "replayed": True}
    # Extra cut on a copy to test long-lived replay. No new evidence.
    test = shutil.copytree(book, folder / "third")
    d = extend_trace(test, c["checkpoint"], [], 17)
    assert inspect_trace(test, cut=14, focus="q3") == prev
    assert inspect_trace(test, cut=16, focus="q3") == newer
    assert (
        inspect_trace(test, check=d["checkpoint"])["view"]["fixed"]["state"]
        == "incomplete"
    )
    assert extend_trace(test, b["checkpoint"], news, 16) == {**c, "replayed": True}
    assert inspect_trace(test)["seq"] == 4 and inspect_trace(book)["seq"] == 3
    return dict(
        early="incomplete",
        source="fir",
        complete_at=16,
        initial_candidate=14,
        entries=[len(start), len(start) + len(news)],
        q3=sorted(possibilities),
        allocations={
            k: {q: e["release"] for q, e in v.items()} for k, v in possibilities.items()
        },
        refusals=5,
        replay_cuts=3,
    )


def writer(mode):
    directory = Path("local")
    pre = inspect_trace(directory)["checkpoint"]
    _, _, events = fixture()
    if mode.startswith("race"):
        # Establish the predecessor in every process before allowing a single write.
        print("ready", flush=True)
        assert sys.stdin.readline() == "go\n"
        events[0]["id"] = mode
    else:
        original = sqlite3.connect

        class Crash(sqlite3.Connection):
            def execute(self, query, *args):
                if query == "COMMIT" and mode == "before":
                    os._exit(31)
                answer = super().execute(query, *args)
                if query == "COMMIT" and mode == "after":
                    os._exit(32)
                return answer

        sqlite3.connect = lambda *a, **kw: original(*a, **kw, factory=Crash)
    try:
        saved = extend_trace(directory, pre, events, 16)
    except ValueError:
        return 24
    assert not saved["replayed"]
    return 0


def processes(folder):
    path = folder / "local"
    rules, first, events = fixture()
    pin = open_trace(path, rules)["checkpoint"]
    base = extend_trace(path, pin, first, 14)["checkpoint"]
    cmd = [sys.executable, "-B", str(HERE / "intake.py"), "child"]
    for i, mode in enumerate(["before", "after"]):
        assert subprocess.run([*cmd, mode], cwd=folder, timeout=30).returncode == 31 + i
        restored = inspect_trace(path, check=base)
        assert restored["seq"] == 2 + i
        assert restored["cuts"][-1]["state"] == ("unique" if i else "incomplete")
    assert extend_trace(path, base, events, 16)["replayed"]
    shutil.move(path, folder / "recovered")
    shutil.copytree(folder / "previous", path)
    base = inspect_trace(path)["checkpoint"]
    workers = []
    try:
        for i in range(4):
            workers.append(
                subprocess.Popen(
                    [*cmd, "race" + str(i)],
                    cwd=folder,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    text=True,
                )
            )
        assert all(p.stdout.readline() == "ready\n" for p in workers)
        for p in workers:
            p.stdin.write("go\n")
            p.stdin.close()
        results = [p.wait(timeout=30) for p in workers]
    finally:
        for p in workers:
            if p.poll() is None:
                p.kill()
                p.wait()
            p.stdout.close()
            p.stdin.close()
    assert sorted(results) == [0, 24, 24, 24]
    events[0]["id"] = "race" + str(results.index(0))
    receipt = extend_trace(path, base, events, 16)
    assert receipt["replayed"] and receipt["seq"] == 3
    rebuilt = inspect_trace(path, check=receipt["checkpoint"])
    assert rebuilt["seq"] == 3 and not rebuilt["execution_authorized"]
    return dict(
        interruptions=["before_commit", "after_commit"],
        recoveries=[2, 3],
        accepted=1,
        conflicts=3,
        retried=True,
    )


def audit():
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        return dict(receipt_check=receive(directory), processes=processes(directory))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable assertions")
    if len(sys.argv) == 3 and sys.argv[1] == "child":
        raise SystemExit(writer(sys.argv[2]))
    print(json.dumps(audit(), indent=2, sort_keys=True))
