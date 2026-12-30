"""Paired handoff and two concurrent writers, on synthetic data only."""

import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
if (HERE.parents[1] / "corework/balance.py").exists():
    sys.path.insert(0, str(HERE.parents[1]))
from corework.balancebook import extend_balance, inspect_balance, open_balance  # noqa: E402


def fixture():
    jobs, events = {}, []
    trial = {"cedar": (1, 18, 24), "reed": (0, 12, 26)}
    for side, offset in (("cedar", 3), ("reed", 4)):
        for i, moment in enumerate(trial[side]):
            key = side + str(i + 1)
            a = 12 * i
            jobs[key] = [side, a, 1, 4]
            for arm, submit, begin in (
                ("base", a, a + offset),
                ("trial", moment, moment),
            ):
                seen = 33 if arm == "trial" and key == "cedar2" else begin + 1
                events.append(
                    dict(arm=arm, id=key, times=[submit, begin, begin + 1], seen=seen)
                )
    events.sort(key=lambda x: x["seen"])
    manifest = dict(capacity=1, jobs=jobs, ready={k: v[1] for k, v in jobs.items()})
    return manifest, events[:-1], events[-1:]


def reject(fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except ValueError:
        return
    raise AssertionError("unexpected acceptance")


def receive(home):
    manifest, first, extra = fixture()
    book = home / "study"
    a = open_balance(book, manifest)["checkpoint"]
    b = extend_balance(book, a, first, 31)["checkpoint"]
    prev = inspect_balance(book, check=b)
    assert prev["view"]["state"] == "incomplete" and prev["view"]["verdict"] is None
    assert prev["view"]["bounds"]["trial"]["missing"] == ["cedar2"]
    saved = shutil.copytree(book, home / "old")
    reject(extend_balance, book, b, extra * 2, 34)
    reject(extend_balance, book, b, extra, 33)
    reject(extend_balance, book, a, extra, 34)
    assert inspect_balance(book) == prev
    c = extend_balance(book, b, extra, 34)
    assert c["seq"] == 3 and not c["replayed"]
    after = inspect_balance(book, check=c["checkpoint"], focus="cedar3")
    assert inspect_balance(book, check=b, cut=31) == prev
    assert extend_balance(book, b, extra, 34) == {**c, "replayed": True}
    reject(extend_balance, book, b, [], 34)
    reject(inspect_balance, saved, check=c["checkpoint"])
    reject(inspect_balance, book, check=c["checkpoint"], cut=31)
    reject(inspect_balance, book, check=c["version"])
    assert after == inspect_balance(book, focus="cedar3")
    view = after["view"]
    assert not view["execution_authorized"] and view["state"] == "complete"
    assert view["verdict"]["net"] == 12 and not view["verdict"]["joint"]
    assert view["verdict"]["harmed"] == ["cedar"]
    assert view["verdict"]["better"] == ["reed"]
    assert view["delta"]["sides"]["cedar"]["slower"] == ["cedar2"]
    assert view["delta"]["delta"]["cedar2"] == 3
    trial = view["arms"]["trial"]["history"]
    assert trial["focus"]["recent"] == [[1, 2], [6, 7]]
    assert trial["earliest_fit"] is None
    assert trial["curve"][-1]["min_disagreements"] == 1
    by_side = {arm: r["by_side"] for arm, r in view["arms"].items()}
    for arm, left, right in (
        ("base", (12, 4, 0), (15, 5, 3)),
        ("trial", (10, 7, 1), (5, 3, 0)),
    ):
        for side, line in (("cedar", left), ("reed", right)):
            assert tuple(by_side[arm][side][k] for k in ("total", "worst", "late")) == line
    return dict(
        cuts=[r["received"] for r in after["cuts"]],
        scores=by_side,
        verdict=view["verdict"],
        affected="cedar2",
        horizon=trial["focus"],
        conflicts=trial["curve"][-1],
        rejected=7,
        older_preserved=True,
        retried=True,
    )


def writer(mode):
    directory = Path("local")
    pre = inspect_balance(directory)["checkpoint"]
    _, _, events = fixture()
    if mode.startswith("race"):
        # Both writers pin the exact same original prefix.
        print("ready", flush=True)
        assert sys.stdin.readline() == "go\n"
        if mode == "race1":
            events[0]["seen"] = 32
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
        saved = extend_balance(directory, pre, events, 34)
    except ValueError:
        return 24
    assert not saved["replayed"]
    return 0


def processes(home):
    path = home / "local"
    shutil.copytree(home / "old", path)
    base = inspect_balance(path)["checkpoint"]
    _, _, events = fixture()
    cmd = [sys.executable, "-B", str(HERE / "intake.py"), "child"]
    for i, mode in enumerate(("before", "after")):
        assert subprocess.run([*cmd, mode], cwd=home, timeout=60).returncode == 31 + i
        restored = inspect_balance(path, check=base)
        assert restored["seq"] == 2 + i
        assert restored["view"]["state"] == ("complete" if i else "incomplete")
    assert extend_balance(path, base, events, 34)["replayed"]
    shutil.move(path, home / "recover")
    shutil.copytree(home / "old", path)
    workers = []
    try:
        for i in range(2):
            workers.append(
                subprocess.Popen(
                    [*cmd, "race" + str(i)],
                    cwd=home,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    text=True,
                )
            )
        assert all(p.stdout.readline() == "ready\n" for p in workers)
        for p in workers:
            p.stdin.write("go\n")
            p.stdin.close()
        results = [p.wait(timeout=60) for p in workers]
    finally:
        for p in workers:
            if p.poll() is None:
                p.kill()
                p.wait()
            p.stdin.close()
            p.stdout.close()
    assert sorted(results) == [0, 24]
    events[0]["seen"] = 33 - results.index(0)
    receipt = extend_balance(path, base, events, 34)
    assert receipt["replayed"] and receipt["seq"] == 3
    rebuilt = inspect_balance(path, check=receipt["checkpoint"])
    assert rebuilt["seq"] == 3 and not rebuilt["execution_authorized"]
    assert inspect_balance(path, cut=31) == inspect_balance(home / "old")
    return dict(
        interruptions=["before_commit", "after_commit"],
        recoveries=[2, 3],
        accepted=1,
        conflicts=1,
        retried=True,
    )


def audit():
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        return dict(handoff=receive(directory), processes=processes(directory))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable assertions")
    if len(sys.argv) == 3 and sys.argv[1] == "child":
        raise SystemExit(writer(sys.argv[2]))
    print(json.dumps(audit(), indent=2, sort_keys=True))
