"""Replay the synthetic handoff. Includes two independent writer processes."""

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
if (HERE.parents[1] / "corework/precedent.py").is_file():
    sys.path.insert(0, str(HERE.parents[1]))
from corework.precedent import review
from corework.precedentbook import extend_book, inspect_book, open_book


def fixture():
    ids = "lime elm birch oak cedar fir ash".split()
    order = {"A": ["a"], "B": ["b"], "C": ["c", "d"]}
    cols = ["pallet", "inlet", "ticket"]
    plan = {
        "anchor": "a",
        "base": 3,
        "trial": 1,
        "columns": cols,
        "decisions": [],
        "scope": {
            "order": order,
            "limits": {"A": 6, "B": 3, "C": 3},
            "primary": ["A", "B"],
            "required": cols + ["load"],
        },
    }
    values = [
        (0, 0, 0),
        (1, 1, 0),
        (1, 0, 0),
        (1, 0, 0),
        (1, 0, 7),
        (1, 1, 1),
        (1, 0, 99),
    ]
    events = []
    for i, key in enumerate(ids):
        at = 12 + 20 * i
        plan["decisions"].append({"at": at, "id": key})
        for name, val in zip(cols, values[i], strict=True):
            when = at + int((key, name) == ("fir", "ticket"))
            events.append(
                dict(kind="cue", id=key, column=name, value=val, known=when, seen=when)
            )
        events.append(
            dict(
                kind="action",
                id=key,
                value=1 if key in ("cedar", "ash") else 3,
                seen=160 if key == "fir" else at,
            )
        )
        raw = []
        table = {}
        for arm, choice in (("left", 3), ("right", 1)):
            table[arm] = {
                n: {k: [v, at] for k in "abcd"}
                for n, v in zip(cols + ["load"], values[i] + (4,), strict=True)
            }
            for job in "abcd":
                start = at + 2 * int(job == "d")
                wait = choice if job == "a" else 0
                d = {"a": 4, "b": 2, "c": 3, "d": 5}[job]
                downstream = (
                    job == "c" and key in {"elm", "oak", "cedar"} and choice == 1
                )
                done = start + wait + d + int(downstream)
                for kind, v in zip(
                    ("arrive", "wait", "send", "done", "known"),
                    (start, wait, start + wait, done, done),
                    strict=True,
                ):
                    raw.append(
                        dict(
                            kind=kind,
                            value=v,
                            arm=arm,
                            id=job,
                            seen=start if kind == "wait" else v,
                        )
                    )
        ready = {"birch": 92, "oak": 93}.get(key, at + 7)
        seen = {"birch": 160, "oak": 95}.get(key, ready)
        events.append(
            dict(
                id=key,
                kind="pair",
                case=dict(order=order, events=sorted(raw, key=lambda r: r["seen"])),
                conditions=table,
                ready=ready,
                seen=seen,
            )
        )
    events.sort(key=lambda r: r["seen"])
    return (
        plan,
        [e for e in events if e["seen"] < 160],
        [e for e in events if e["seen"] >= 160],
    )


def observations(old, new):
    def row(view, name):
        return next(x for x in view["rows"] if x["id"] == name)

    a, b = row(old, "cedar"), row(new, "cedar")
    first, now = a["prior"], b["prior"]
    assert (
        first["state"] == "ambiguous"
        and first["pending"] == ["birch"]
        and first["late"] == ["oak"]
    )
    assert first["support"] == ["lime"] and first["against"] == ["elm"]
    assert a["single"] is None and b["single"] is True
    assert now["usable"] == ["lime", "elm", "birch"]
    assert now["state"] == "consistent" and now["support"] == ["lime", "birch"]
    assert now["settled"] and now["against"] == []
    assert a["at_decision"] == b["at_decision"] and b["at_decision"]["pending"] == [
        "birch",
        "oak",
    ]
    assert row(new, "fir")["prior"]["target"] == dict(
        values=[1, 1, None], late=[2], missing=[]
    )
    assert row(new, "ash")["prior"]["clash"] == ["birch", "oak"]
    result = b["outcome"]
    assert (
        result["change"] == -1
        and result["label"] == "harm"
        and result["slower"] == ["c"]
    )
    assert result["sides"] == {
        "A": dict(change=-2, worst=-2, late=-1),
        "B": dict(change=0, worst=0, late=0),
        "C": dict(change=1, worst=0, late=1),
    }
    return {
        "received": [old["received"], new["received"]],
        "first": first["state"],
        "late": now["state"],
        "then": b["at_decision"]["state"],
        "pending": b["at_decision"]["pending"],
        "sides": result["sides"],
        "slower": result["slower"],
        "conflict": row(new, "ash")["prior"]["clash"],
    }


def expect_rejection(fn, *args, **kw):
    try:
        fn(*args, **kw)
    except (ValueError, sqlite3.DatabaseError):
        return
    raise AssertionError("accepted invalid change")


def compete(folder, events, previous, identical):
    # Each child has its own interpreter and CLI. A parent gate releases both.
    args = [
        sys.executable,
        "-B",
        "-c",
        "import sys;sys.stdin.buffer.read(1);from corework.cli import main;raise SystemExit(main())",
        "extend-precedent",
        "replica",
        "pending.json",
        "--at",
        previous,
        "--before",
    ]
    (folder / "pending.json").write_text(json.dumps(events))
    env = dict(
        os.environ,
        PYTHONPATH=str(Path(sys.modules["corework"].__file__).resolve().parents[1]),
        PYTHONDONTWRITEBYTECODE="1",
    )
    workers = [
        subprocess.Popen(
            [*args, str(cut)],
            cwd=folder,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        for cut in [161, 161 if identical else 162]
    ]
    for p in workers:
        p.stdin.write(b"x")
        p.stdin.flush()
    results = [p.communicate(timeout=120) for p in workers]
    assert sorted(p.returncode for p in workers) == ([0, 0] if identical else [0, 2])
    receipts = [json.loads(data) for data, _ in results if data]
    assert len({r["checkpoint"] for r in receipts}) == 1
    ticket = inspect_book(folder / "replica", check=receipts[0]["checkpoint"])
    assert ticket["seq"] == 3 and ticket["view"]["received"] == 35
    return len(receipts)


def exercise():
    plan, first, late = fixture()
    full = {"plan": plan, "events": first + late}
    before = review(full, 160)
    after = review(full, 161)
    result = observations(before, after)
    p = review(full, 161, focus="cedar")["rows"][0]["prior"]
    assert p["minimal"] == [["inlet"]]
    without = {r["without"]: r["state"] for r in p["leave_one_out"]}
    assert without == {"lime": "consistent", "elm": "unseen", "birch": "ambiguous"}
    result.update(without=without, minimal=p["minimal"])
    accepted = []
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        path = root / "book"
        op = open_book(path, plan)
        a = extend_book(path, op["checkpoint"], first, 160)
        local = inspect_book(path, check=a["checkpoint"])
        assert local["view"] == before
        for i, same in enumerate((True, False)):
            branch = root / str(i)
            shutil.copytree(path, branch / "replica")
            accepted.append(compete(branch, late, a["checkpoint"], same))
        expect_rejection(extend_book, path, op["checkpoint"], late, 161)
        expect_rejection(extend_book, path, a["checkpoint"], late + late, 161)
        b = extend_book(path, a["checkpoint"], late, 161)
        again = extend_book(path, a["checkpoint"], late, 161)
        assert again["replayed"] and b["checkpoint"] == again["checkpoint"]
        assert inspect_book(path, check=b["checkpoint"])["view"] == after
        assert inspect_book(path, check=a["checkpoint"], cut=160) == local
        expect_rejection(inspect_book, path, check=b["checkpoint"], cut=160)
        other = open_book(root / "foreign", plan)
        expect_rejection(inspect_book, path, check=other["checkpoint"])
        conn = sqlite3.connect(path / "precedent.sqlite")
        with conn:
            conn.execute("UPDATE corework_journal_v1 SET digest='broken' WHERE seq=3")
        conn.close()
        expect_rejection(inspect_book, path, cut=160)
        expect_rejection(review, {"plan": plan, "events": list(reversed(first))}, 1)
        follow = next(e for e in late if e["kind"] == "pair")
        follow["conditions"]["right"]["load"]["c"][0] = 0
        expect_rejection(review, full, 160)
    return dict(
        desk=result,
        writers=dict(
            same_success=accepted[0], different_success=accepted[1], cuts_per_copy=2
        ),
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable checks")
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    result = exercise()
    if args.check:
        assert result == json.loads((HERE / "relief.json").read_text())
        print("prior cut, evidence, single departure, two writers and recovery OK")
    else:
        print(json.dumps(result, indent=2, sort_keys=True))
