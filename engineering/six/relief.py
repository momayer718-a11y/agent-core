"""Independent desk exercise, reproducible local writers and audit receipts."""

import argparse
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
if (HERE.parents[1] / "corework/contrast.py").is_file():
    sys.path.insert(0, str(HERE.parents[1]))
from corework.contrast import contrast, describe
from corework.contrastbook import extend_contrast, inspect_contrast, open_contrast


def fixture():
    order = {s: [s + str(i) for i in range(1, 6)] for s in ("maple", "pine")}
    events = []
    for arm in ("left", "right"):
        for side, work in order.items():
            for j, k in enumerate(work, 1):
                a = 10 * j + 5 * (arm == "right" and side == "pine" and j >= 3)
                w = 2 * int(side == "maple" and (arm == "left" or j < 4))
                sent = a + w + int(arm == "right" and k == "pine4")
                end = sent + 2 + int(arm == "left" and k == "maple3")
                known = 43 if k == "maple3" else end
                for kind, v in [
                    ("arrive", a),
                    ("wait", w),
                    ("send", sent),
                    ("done", end),
                    ("known", known),
                ]:
                    seen = a if kind == "wait" else v
                    if k == "maple3" and arm == "right" and kind == "known":
                        seen = 70
                    events.append(dict(arm=arm, id=k, kind=kind, value=v, seen=seen))
    events.sort(key=lambda e: e["seen"])
    return {"order": order}, events[:-1], events[-1:]


def reject(fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except ValueError:
        return
    raise AssertionError("unexpected acceptance")


def desk(path):
    book = path / "book"
    jobs, one, two = fixture()
    pin = open_contrast(book, jobs)["checkpoint"]
    old = extend_contrast(book, pin, one, 70)["checkpoint"]
    initial = inspect_contrast(book, check=old)
    prior = initial["view"]
    assert prior["missing"] == {"left": {}, "right": {"maple3": ["known"]}}
    assert prior["sides"]["maple"]["relation"] == "unknown"
    assert prior["sides"]["maple"]["action"]["id"] == "maple4"
    assert prior["sides"]["maple"]["local"]["blocked_by"] == "maple4"
    assert prior["sides"]["pine"]["relation"] == "local_only"
    shutil.copytree(book, path / "prior")
    reject(extend_contrast, book, pin, two, 71)
    reject(extend_contrast, book, old, two, 70)
    reject(extend_contrast, book, old, two * 2, 71)
    reject(extend_contrast, book, old, [{**two[0], "value": 32}], 71)
    reject(extend_contrast, book, old, [{**two[0], "seen": 69}], 71)
    assert inspect_contrast(book) == initial
    receipt = extend_contrast(book, old, two, 71)
    final = inspect_contrast(book, check=receipt["checkpoint"], focus="maple4")
    reject(extend_contrast, book, old, [], 71)
    reject(inspect_contrast, book, check=receipt["checkpoint"], cut=70)
    reject(inspect_contrast, path / "prior", check=receipt["checkpoint"])
    assert inspect_contrast(book, check=old, cut=70) == initial
    assert extend_contrast(book, old, two, 71) == {**receipt, "replayed": True}
    view = final["view"]
    assert not final["execution_authorized"] and not view["execution_authorized"]
    assert view == contrast({**jobs, "events": one + two}, 71, focus="maple4")
    assert prior == contrast({**jobs, "events": one + two}, 70)
    m, p = view["sides"].values()
    assert [m["local"]["id"], m["action"]["id"]] == ["maple5", "maple4"]
    assert m["local"]["proved_at"] == 70 and m["action"]["proved_at"] == 40
    assert m["relation"] == "action_first" and m["fixed_rule"]["local"]["minimum"] == 1
    assert p["local"]["id"] == "pine3" and p["action"]["state"] == "same"
    assert m["costs"]["faster_right"] == ["maple3", "maple4", "maple5"]
    assert p["costs"]["slower_right"] == ["pine4"]
    assert p["costs"]["change"] == [0, 1, 0, 0, 1]
    totals = {
        side: [
            [row["costs"][k]["total"][-1], row["costs"][k]["worst"]]
            for k in ("left", "right")
        ]
        for side, row in view["sides"].items()
    }
    assert totals == {"maple": [[21, 5], [16, 4]], "pine": [[10, 2], [11, 3]]}
    focus = view["focus"]["sources"]
    assert all(v["frame"][-1] == [10, 2, 2, None, None] for v in focus)
    assert "当时尚不知道结果" in describe(view)
    return dict(
        received=[x["received"] for x in final["cuts"]],
        earliest={"maple": ["maple5", "maple4"], "pine": ["pine3", None]},
        times=totals,
        minimum=1,
        slower=["pine4"],
        rejections=8,
        replay=True,
    )


def writer(role):
    path = Path("local")
    pin = inspect_contrast(path)["checkpoint"]
    _, _, rows = fixture()
    if role in ("race0", "race1"):
        print("ready", flush=True)
        assert sys.stdin.readline() == "go\n"
        if role == "race1":
            rows[0]["value"] = 44
    else:
        connect = sqlite3.connect

        class Interrupted(sqlite3.Connection):
            def execute(self, query, *args):
                if query == "COMMIT" and role == "before":
                    os._exit(31)
                answer = super().execute(query, *args)
                if query == "COMMIT" and role == "after":
                    os._exit(32)
                return answer

        sqlite3.connect = lambda *a, **kw: connect(*a, **kw, factory=Interrupted)
    try:
        out = extend_contrast(path, pin, rows, 71)
    except ValueError:
        return 24
    assert not out["replayed"]
    return 0


def processes(home):
    path = home / "local"
    shutil.copytree(home / "prior", path)
    pin = inspect_contrast(path)["checkpoint"]
    _, _, events = fixture()
    cmd = [sys.executable, "-B", str(HERE / "relief.py"), "--writer"]
    for n, role in enumerate(("before", "after")):
        run = subprocess.run([*cmd, role], cwd=home, timeout=90)
        assert run.returncode == 31 + n
        read = inspect_contrast(path, check=pin)
        assert read["seq"] == 2 + n and read["view"]["complete"] == bool(n)
    assert extend_contrast(path, pin, events, 71)["replayed"]
    shutil.move(path, home / "recovered")
    shutil.copytree(home / "prior", path)
    workers = []
    try:
        for n in range(2):
            workers.append(
                subprocess.Popen(
                    [*cmd, "race" + str(n)],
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
        codes = [p.wait(timeout=90) for p in workers]
    finally:
        for p in workers:
            if p.poll() is None:
                p.kill()
            p.wait()
            p.stdin.close()
            p.stdout.close()
    assert sorted(codes) == [0, 24], codes
    events[0]["value"] = 43 + codes.index(0)
    out = extend_contrast(path, pin, events, 71)
    assert out["replayed"] and out["seq"] == 3
    assert inspect_contrast(path, check=pin, cut=70) == inspect_contrast(home / "prior")
    assert inspect_contrast(path, check=out["checkpoint"])["view"]["complete"]
    return dict(committed=1, conflicts=1, retry=True, crash_replay=[2, 3])


def audit():
    with tempfile.TemporaryDirectory() as path:
        home = Path(path)
        return dict(desk=desk(home), processes=processes(home))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--writer", choices=["before", "after", "race0", "race1"])
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    if args.writer:
        raise SystemExit(writer(args.writer))
    result = audit()
    if args.check:
        assert result == json.loads((HERE / "relief.json").read_bytes())
        print("Recovery, competing writes, cutoffs and new receipts verified.")
    else:
        print(json.dumps(result, sort_keys=True, indent=2))
